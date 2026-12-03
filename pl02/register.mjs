// Observe actual registered schemas using the exported profile, without a DSH host.
import {mkdtemp, readFile, rm, writeFile} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {tmpdir} from 'node:os'
import {join, resolve} from 'node:path'
import {pathToFileURL} from 'node:url'

const [stage18, directory, output] = process.argv.slice(2).map(path => resolve(path))
const {apply: stage} = await import(pathToFileURL(join(stage18, 'research/stage18/index.mjs')))
const {apply: disclose} = await import(pathToFileURL(join(directory, 'research/capability_directory/index.mjs')))
const temporary = await mkdtemp(join(tmpdir(), 'pl02-register-'))
const plan = join(temporary, 'plan.json')
await writeFile(plan, JSON.stringify({nodes: [], clock: []}))
const baseConfig = {
  authorizedSource: join(temporary, 'registration-only.mp4'),
  studyBundle: {directory: temporary, bindingSha: 'registration-only'},
  planPath: plan,
  processLocks: false,
}

function capture(apply, config) {
  const tools = new Map()
  apply({effect: f => f(), tools: {register: tool => tools.set(tool.name, tool)}, get: () => undefined}, config)
  return {
    tools: [...tools.keys()].sort(),
    routes: tools.get('evidence_routes')?.parameters.properties.channel.enum ?? [],
  }
}

try {
  const stages = Object.fromEntries(['A','B','C','D'].map(mode => [
    mode, capture(stage, {...baseConfig, navigationMode: mode, amrEnabled: mode === 'D'}),
  ]))
  const staticDirectory = capture(disclose, {...baseConfig, navigationMode: 'D', disclosureMode: 'static'})
  const dynamicDirectory = capture(disclose, {...baseConfig, navigationMode: 'D', disclosureMode: 'dynamic'})
  const bytes = await readFile(join(directory, 'video_observer_offline060/capability_catalog.json'))
  const catalog = JSON.parse(bytes)
  const ids = [
    'spatial_relation_evidence.scoped_point_and_group_relations',
    'spatial_relation_evidence.discrete_relation_evolution',
    'scope_refinement.amr_time_space_refine',
    'original_access.direct_pts_delivery',
  ]
  const entries = Object.fromEntries(ids.map(id => {
    const {basis, provides, preconditions, tools, kind} = catalog.capabilities[id]
    return [id, {basis, provides, preconditions, tools, kind}]
  }))
  await writeFile(output, JSON.stringify({
    stages, staticDirectory, dynamicDirectory, entries,
    schema: catalog.schema_version,
    catalog_sha256: createHash('sha256').update(bytes).digest('hex'),
    catalog_entries: Object.keys(catalog.capabilities).length,
    catalog_tools: Object.keys(catalog.tools).length,
  }) + '\n')
} finally {
  await rm(temporary, {recursive:true, force:true})
}
