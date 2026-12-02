import {pathToFileURL} from 'node:url';
import path from 'node:path';
const root=process.argv[2];
const {calculatorConfigs}=await import(pathToFileURL(path.join(root,'frontend/src/features/calculator/calculatorConfig.js')));
const parsers=await import(pathToFileURL(path.join(root,'frontend/src/utils/parsers.js')));
const forms=Object.entries(calculatorConfigs).flatMap(([category,modes])=>Object.entries(modes).map(([mode,c])=>({category,mode,endpoint:c.endpoint,operations:c.operations,fields:c.fields.map(f=>f.name),fieldTypes:c.fields.map(f=>f.type)})));
const checks=[];
function test(name,fn,expected,throws=false){let actual,error;try{actual=fn()}catch(e){error=e.message}checks.push({name,passed:throws?Boolean(error):!error&&JSON.stringify(actual)===JSON.stringify(expected),expected:throws?'reject':expected,actual,error})}
test('numeric list',()=>parsers.parseArray('1, 2, 3'),[1,2,3]);
test('matrix rows',()=>parsers.parseMatrix('1,2\n3,4'),[[1,2],[3,4]]);
test('ragged rows rejected',()=>parsers.parseMatrix('1,2\n3'),null,true);
test('invalid number rejected',()=>parsers.parseFieldValue({type:'number',label:'Value'},'oops'),null,true);
test('blank optional number',()=>parsers.parseFieldValue({type:'numberOptional',label:'Bound'},''),undefined);
test('empty numeric list element rejected',()=>parsers.parseArray('1,,3'),null,true);
console.log(JSON.stringify({formCount:forms.length,configuredOperationCount:forms.reduce((n,f)=>n+f.operations.length,0),forms,parserChecks:checks,limitation:'Pure config/parser execution, not browser rendering or full migration parity'}));
