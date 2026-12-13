const {createWorker}=require('tesseract.js');
const {langPath}=require('@tesseract.js-data/eng');
(async()=>{
 const worker=await createWorker('eng',1,{langPath,cacheMethod:'none'});
 try{
 const input=require('node:fs').readFileSync(0);
 const {data:{text,confidence}}=await worker.recognize(input);
 process.stdout.write(JSON.stringify({text,confidence}));
 } finally {await worker.terminate()}
})().catch(()=>process.exit(1))
