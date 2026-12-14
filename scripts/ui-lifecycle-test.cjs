// Exercise the real app.js render/form functions with a small DOM double; no browser required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const nodes = new Map();
function element() {
 return {value:'',textContent:'',innerHTML:'',hidden:false,disabled:false,open:false,
  classList:{toggle(){}},parentNode:{append(){}},listeners:{},
  addEventListener(name,fn){this.listeners[name]=fn;},setAttribute(){},reset(){},
  insertAdjacentHTML(_,html){this.innerHTML+=html;},showModal(){this.open=true;},close(){this.open=false;}};
}
function get(id){if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);}
const context=vm.createContext({console,AbortController,
 setTimeout(){return 1;},clearTimeout(){},location:{hash:''},
 document:{querySelector:get,querySelectorAll(){return [];},createElement:element,body:{append(){}}},
 window:{addEventListener(){}},
 fetch:async()=>({ok:true,status:200,headers:{get:()=> 'application/json'},json:async()=>[]})});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../services/repair-service/src/main/resources/static/app.js'),'utf8'),context);
function run(code){return vm.runInContext(code,context);}
(async()=>{
 run(`currentRole='ADMIN'; state.technicians=[]; state.orders=[]; state.residents=[];`);
 run(`showDetail({id:1,status:'ACCEPTED',category:'PLUMBING',completionNote:'<script>bad()</script>'});`);
 assert.match(get('#detail-body').innerHTML,/data-operation="complete"/);
 assert.ok(!get('#detail-body').innerHTML.includes('<script>bad()'));
 assert.match(get('#detail-body').innerHTML,/&lt;script&gt;/);
 run(`showDetail({id:2,status:'COMPLETED',category:'PLUMBING'});`);
 assert.match(get('#detail-body').innerHTML,/data-operation="rework"/);
 assert.match(get('#detail-body').innerHTML,/data-operation="close"/);
 run(`showDetail({id:3,status:'CLOSED',category:'PLUMBING'});`);
 assert.doesNotMatch(get('#detail-body').innerHTML,/data-operation="complete"|data-operation="close"/);
 run(`currentRole='RESIDENT'; showDetail({id:4,status:'COMPLETED',category:'PLUMBING'});setView('technicians');`);
 assert.doesNotMatch(get('#detail-body').innerHTML,/data-operation=/);
 assert.equal(get('#create').hidden,true);
 run(`currentRole='ADMIN';openForm('complete',{id:5});`);
 assert.match(get('#form-fields').innerHTML,/name="note".*maxlength="1000".*required/);
 run(`state.orders=[{id:1,status:'CLOSED',category:'PLUMBING'},{id:2,status:'COMPLETED',category:'PLUMBING'}];`);
 get('#status-filter').value='CLOSED';
 assert.equal(run('filteredOrders().length'),1);
 assert.equal(run('filteredOrders()[0].id'),1);
 await Promise.resolve();
 console.log('UI logic PASS: lifecycle actions, resident controls, closed filter and escaped notes');
})().catch(e=>{console.error(e);process.exitCode=1;});
