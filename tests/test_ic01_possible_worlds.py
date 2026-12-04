"""Independent truth-table oracle for the IC-01 retrieval constraint solver."""
from itertools import combinations, combinations_with_replacement, product
import unittest

from prediloom import CapabilityCatalog, CapabilityProfile, RequirementClause, RequirementForm, retrieve_candidates

NAMES = ("a", "b", "c")
TRI_STATES = tuple(product((0, 1, None), repeat=len(NAMES)))


def powerset(names):
    return [v for length in range(len(names)+1) for v in combinations(names, length)]


class PossibleWorldAudit(unittest.TestCase):
    def test_all_two_clause_forms_and_mixed_triples(self):
        profiles = tuple(CapabilityProfile(
            str(i), frozenset(k for k,v in zip(NAMES, row) if v == 1),
            unknown_attributes=frozenset(k for k,v in zip(NAMES, row) if v is None),
        ) for i,row in enumerate(TRI_STATES))
        catalog = CapabilityCatalog(NAMES, profiles)
        complete = tuple(dict(zip(NAMES, v)) for v in product((0, 1), repeat=3))
        worlds = [[world for world in complete
                   if all(s is None or world[k] == s for k,s in zip(NAMES, row))] for row in TRI_STATES]
        clauses = [RequirementClause(keys, operator=op, answer=answer)
                   for keys in powerset(NAMES)[1:] for op in ("any", "all") for answer in ("yes", "no")]
        ignored = (RequirementClause(("a",), answer="unknown"), RequirementClause(("b",), answer="not_needed"))
        pairs = list(combinations_with_replacement(clauses, 2))
        mixed = [pair + (clauses[(n * 11) % len(clauses)],) for n,pair in enumerate(pairs[::3])]
        for clauseset, excluded in product([(), *pairs, *mixed], powerset(NAMES)):
            def accepts(world):
                if any(world[k] for k in excluded):
                    return False
                return all((all if c.operator == "all" else any)(world[k] for k in c.terms) == (c.answer == "yes")
                           for c in clauseset)
            satisfied = [sum(accepts(w) for w in candidates) for candidates in worlds]
            definite = tuple(str(i) for i,result in enumerate(satisfied) if result == len(worlds[i]))
            possible = tuple(str(i) for i,result in enumerate(satisfied) if 0 < result < len(worlds[i]))
            result = retrieve_candidates(catalog, RequirementForm(questions=clauseset+ignored, excluded=excluded))
            self.assertEqual((result.matches, result.possible_with_unknown), (definite, possible),
                             (clauseset,excluded))
        print(f"Independent possible-worlds: {(len(pairs)+len(mixed)+1)*8} forms × {len(profiles)} profiles")


if __name__ == "__main__":
    unittest.main()
