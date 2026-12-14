"""Check optional phase-4 proposals against a read-only snapshot. No tool execution."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'phase-4'), str(HERE.parents[2])]
from advisor import Need, View, advise


def assess(book, registry):
    """Use a verified EW projection and actual stdio registry supplied by the offline scorer."""
    answers = {}
    for kind in ('exists','first','click','persistence'):
        status = book.answer(kind)
        channel, cue, _ = book.text['subtitle']
        view = View(book.scope.ticks, book.scope.time_base, book.unseen, status.status, status.reason,
                    status.witness, channel, cue)
        step = advise(Need(kind), view, registry)
        if status.status != 'unknown':
            assert step.decision == 'stop_supported' and step.choice is None
        elif kind in ('click','persistence') or not view.unseen:
            assert step.decision == 'stop_unknown' and step.choice is None
        else:
            assert step.decision == 'recheck' and step.choice.tool == 'delivery_request'
            proposed = step.choice.args['pts']
            assert proposed and set(proposed) <= set(view.unseen)
            if view.witness is not None:
                assert all(t < view.witness for t in proposed)
        answers[kind] = step.decision
    return answers


class Limits(unittest.TestCase):
    def test_no_proposal_without_a_verifier(self):
        view = View((0,4,9), '1/1000', (4,), 'unknown', 'unseen_prefix', 9)
        tools = {'delivery_request':dict(description='original',
                 inputSchema=dict(properties={'pts':{}, 'reason':{}}))}
        self.assertEqual(advise(Need('first'), view, tools).decision, 'stop_unknown')
        tools['claim_verify'] = dict(description='verify', inputSchema=dict(properties={'evidence_ids':{}}))
        self.assertEqual(advise(Need('first'), view, tools).choice.args['pts'], [4])
        self.assertEqual(advise(Need('first'), view, tools, paused=True).decision, 'pause')

    def test_unresolved_prefix_cannot_be_confirmed(self):
        for kind, status, witness in [('first','first',9),('exists','absent_on_frame_set',None)]:
            view = View((0,4,9), '1/1000', (4,), status, 'incomplete', witness)
            with self.assertRaises(ValueError):
                advise(Need(kind), view, {})


if __name__ == '__main__':
    unittest.main()
