// Run with node scripts/check_frontend_navigation.js. Exercise the actual
// navigation functions with deferred API responses, without a DOM renderer.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('app/static/app.js', 'utf8');
function extract(start, end) {
  return source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
}
const pending = [];
const rendered = [];
const noop = () => {};
const context = vm.createContext({
  URLSearchParams,
  state: { dataFile: 'test.json', mode: 'explore', focusId: 'A', selectedPersonId: 'A', people: [{id:'A'}, {id:'B'}], family: {} },
  fetchJson: () => new Promise(resolve => pending.push(resolve)),
  renderPersonCard: p => rendered.push(p.person.id), renderDetails: noop,
  showPersonPanel: noop, renderRouteOptions: noop, clearCoupleHighlight: noop,
  classifyEdges: x => x, renderGraphView: noop, markSelected: noop,
  syncToolbar: noop, focusContextName: {}, focusSelect: {},
});
vm.runInContext('let personRequestVersion = 0, graphRequestVersion = 0, renderedFocusId = "";'
  + extract('async function loadPersonCard(', 'function renderPersonCard(')
  + extract('async function refreshGraph()', 'async function bootstrap('), context);
const person = id => ({ response: {ok:true}, payload: {person: {id}} });
const graph = id => ({response: {ok:true}, payload: {elements: [], focus_person: {person: {id}}}});
(async () => {
  const first = context.loadPersonCard('A');
  const second = context.loadPersonCard('B');
  pending[1](person('B')); await second;
  pending[0](person('A')); await first;
  assert.deepEqual(rendered, ['B'], 'slow person response must not overwrite latest selection');
  const initial = context.refreshGraph(); pending[2](graph('A')); await initial;
  context.state.selectedPersonId = 'B';
  const options = context.refreshGraph(); pending[3](graph('A'));
  await new Promise(resolve => setImmediate(resolve));
  pending[4](person('B')); await options;
  assert.equal(context.state.selectedPersonId, 'B', 'tree options must preserve inspected relative');
  context.state.focusId = 'B';
  const recenter = context.refreshGraph(); pending[5](graph('B')); await recenter;
  assert.equal(rendered.at(-1), 'B', 'recentring must show new centre');
  const stale = context.loadPersonCard('A');
  context.state.dataFile = 'other.json'; pending[6](person('A')); await stale;
  assert.equal(rendered.at(-1), 'B', 'response from old database must be ignored');
  console.log('Frontend navigation checks passed.');
})().catch(error => { console.error(error); process.exitCode = 1; });
