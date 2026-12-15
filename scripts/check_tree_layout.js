// Run from the project root: node scripts/check_tree_layout.js
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync('app/static/app.js', 'utf8');
const code = source.slice(source.indexOf('const TREE_TRACK_GAP'), source.indexOf('function treeUsesConnectors'));
const ctx = vm.createContext({console, CARD:{w:182,h:80}, clamp:(x,a,b)=>Math.max(a,Math.min(b,x))});
vm.runInContext(code, ctx);
const people = new Map();
const add = (id, sex, order) => people.set(id, {id,sex,layout_order:order});
// Deliberately interleaved API ordering of two ancestral streams.
add('son','M',5); add('wife','F',6);
add('leftFather','M',4); add('leftMother','F',1);
add('rightFather','M',2); add('rightMother','F',3);
const families = [
 {id:'centre',parents:['son','wife'],children:[],parentPath:[],childPath:[]},
 {id:'left',parents:['leftFather','leftMother'],children:['son'],parentPath:[],childPath:[]},
 {id:'right',parents:['rightFather','rightMother'],children:['wife'],parentPath:[],childPath:[]},
];
for (const rankDir of ['TB','BT','LR','RL']) {
 const result = ctx.familyTreeLayout(people, families, {rankDir,coupleGap:46,nodeSep:60,rankSep:110});
 const cross = p => ['LR','RL'].includes(rankDir) ? p.y : p.x;
 assert.ok(Math.max(cross(result.positions.leftFather),cross(result.positions.leftMother)) < Math.min(cross(result.positions.rightFather),cross(result.positions.rightMother)), 'ancestral branches must occupy separate lanes');
 assert.equal(result.report.crossings,0);
 for (const p of Object.values(result.positions)) assert.ok(Number.isFinite(p.x) && Number.isFinite(p.y));
}
console.log('Tree branch separation checks passed in all four orientations.');
if (process.argv[2]) {
 const payload = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
 const model = ctx.prepareTreeElements(payload.elements);
 const persons = new Map(model.elements.filter(e=>e.data.kind==='person').map(e=>[e.data.id,e.data]));
 const result = ctx.familyTreeLayout(persons,model.families,{rankDir:'TB',coupleGap:46,nodeSep:60,rankSep:110});
 for (const p of Object.values(result.positions)) assert.ok(Number.isFinite(p.x) && Number.isFinite(p.y));
 console.log(result.report);
}
