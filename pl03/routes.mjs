// Exercise the frozen VisuReach saved-evidence query handler offline.
import assert from 'node:assert/strict'
import {readFile, writeFile} from 'node:fs/promises'
import {join, resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {performance} from 'node:perf_hooks'

const [plugin, evidencePath, output] = process.argv.slice(2).map(x => resolve(x))
const {installNavigationLinks} = await import(pathToFileURL(join(plugin, 'video_observer_offline060/navigation_links.js')))
const evidence = JSON.parse(await readFile(evidencePath, 'utf8'))
let query
installNavigationLinks((name, _description, properties, _required, handler) => {
  assert.equal(name, 'evidence_routes')
  assert.ok(properties.channel.enum.includes('relation_evolution'))
  query = handler
}, {stage18Measurement: true, stage18Evolution: true}, {
  backend: {
    selection: (_binding, lo, hi) => ({lo: lo ?? -Infinity, hi: hi ?? Infinity}),
    evidence: () => [],
  },
  page: rows => ({items: rows, total: rows.length}),
  loadResult: () => { throw new Error('Unrelated ledger calculation requested') },
})

const reports = []
const timing = []
for (const clip of evidence) {
  const [numerator, denominator] = clip.time_base.split('/').map(Number)
  const allPTS = Array.from(new Set(Object.values(clip.frame_pts).flat())).sort((a,b) => a-b)
  const frames = new Map(allPTS.map(pts => [pts, {pts, seconds: pts*numerator/denominator,
    frame_id: [clip.sha256, pts, clip.time_base].join(':')}]))
  const rows = Object.values(clip.queries).flatMap(q => q.evidence)
  const inputs = new Map(rows.map(row => [JSON.stringify(row), row]))
  const routes = {per_pts:{}, domains_by_pts:{}, evolution:[]}
  const counts = {local_relation:0, local_measurement:0, relation_evolution:0}
  for (const [id, row] of inputs) {
    const sourceIDs = row.pts.map(pts => frames.get(pts).frame_id)
    if (row.goal === 'evolution') {
      routes.evolution.push({id, channel:'R3', pts:row.pts, frame_ids:sourceIDs, roots:row.roots,
        states:row.kind, scope:'witnessed discrete sample route', shared_point_counts:row.shared_point_counts,
        catalogue_addresses:[]})
      counts.relation_evolution++
    } else if (row.goal === 'distance' || row.goal.startsWith('group_')) {
      for (const pts of row.pts) {
        const atSource = routes.per_pts[pts] ??= []
        atSource.push({id, pts:row.pts, source_frame_ids:sourceIDs,
          channel:row.arm ?? 'R0', root:row.root,
          measurement:{relation:row.kind, scope:row.scope ?? 'scoped points', geometry:row.measurement ?? row.support}})
      }
      counts.local_relation++
    } else if (row.goal === 'reference') {
      const pts = row.pts[1]
      const atSource = routes.domains_by_pts[pts] ??= []
      atSource.push({evidence_root_ids:[row.root], role:row.kind,
        measurement:row.measurement, confidence_scope:'held-out reference', comparison_frame_ids:sourceIDs})
      counts.local_measurement++
    }
  }
  const binding = {
    manifest:{video_sha256:clip.sha256, pool:[...frames.values()]},
    ledger:{read:async () => []},
    catalog:{frames:[]},
    relationEvidence:routes,
  }
  const result = {}
  for (const channel of Object.keys(counts)) {
    const durations = []
    let returned
    for (let repeat = 0; repeat < 3; repeat++) {
      const start = performance.now()
      returned = await query(binding, {channel})
      durations.push(performance.now() - start)
      assert.equal(returned.total, counts[channel])
      assert.equal(returned.source_sha256, clip.sha256)
    }
    timing.push({case:clip.case, channel, lookup_ms:durations})
    result[channel] = {saved:counts[channel], returned:returned.total,
      roots:[...new Set(returned.items.flatMap(item => item.roots))].sort(),
      pts:returned.items.map(item => item.pts)}
  }
  reports.push({case:clip.case, channels:result, visual_computations:0})
}
await writeFile(join(output, 'saved_routes.json'), JSON.stringify(reports) + '\n')
await writeFile(join(output, 'route_timing.json'), JSON.stringify(timing) + '\n')
