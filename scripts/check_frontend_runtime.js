// Run from the repository root with Node. Check settings migration and SVG reuse.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('app/static/app.js', 'utf8');
const section = (start, end) => source.slice(source.indexOf(start), source.indexOf(end, source.indexOf(start)));
let stored = {tree:{engine:'dagre',rankSep:160,rankDir:'LR'}};
const settings = vm.createContext({localStorage:{getItem:()=>JSON.stringify(stored)}});
vm.runInContext(section('const LAYOUT_STORAGE_KEY', 'const FAMILY_STORAGE_KEY'), settings);
let result = settings.loadLayoutSettings();
assert.equal(result.tree.engine, 'generations');
assert.equal(result.tree.rankSep,160);
assert.equal(result.tree.rankDir,'LR');
stored.tree.engine = 'force';
assert.equal(settings.loadLayoutSettings().tree.engine,'force');
let builds = 0;
const element = () => ({attrs:{}, isConnected:true, setAttribute(k,v){this.attrs[k]=v;}, append(){}, cloneNode(){return element();}});
const svg = {...element(), classList:{remove(){}}, replaceChildren(group){ builds++; this.group=group; }};
let zoom = 1;
const frames = [];
const ctx = vm.createContext({
 state:{cy:{pan:()=>({x:20,y:30}),zoom:()=>zoom,width:()=>800,height:()=>600}, treeRoutes:[{points:[{x:1,y:2},{x:3,y:4}],cls:'family-trunk'}]},
 treeConnectors:svg, SVG_NS:'http://www.w3.org/2000/svg', treeUsesConnectors:()=>true,
 document:{createElementNS:element,createDocumentFragment:element},
 requestAnimationFrame:callback=>{frames.push(callback);return frames.length;},
});
vm.runInContext(section('let connectorFrame', 'function syncTreeConnectorLayer'),ctx);
ctx.scheduleTreeConnectors();ctx.scheduleTreeConnectors();
assert.equal(frames.length,1,'viewport events must coalesce into one frame');
frames.shift()();
assert.equal(builds,1);
zoom=2;ctx.renderTreeConnectors();
assert.equal(builds,1,'zoom must reuse existing routes');
assert.equal(svg.group.attrs.transform,'translate(20 30) scale(2)');
ctx.state.treeRoutes = [];
ctx.renderTreeConnectors();
assert.equal(builds,2,'a new layout must replace the routes');
console.log('Frontend runtime checks passed.');
