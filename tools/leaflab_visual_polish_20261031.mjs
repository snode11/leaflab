import fs from 'node:fs/promises';
import {C,text} from './leaflab_template_apply_20261029.mjs';
import {audit} from './leaflab_fifty_build_20261030.mjs';

const PREFIX='LeafLab visual QA / ';
export async function apply({presentation}){
  if(presentation.slides.items.length!==50)throw Error('Inspect unexpected slide count before editing');
  const named=(n,name)=>presentation.slides.items[n-1].shapes.items.find(x=>x.toSnapshot().name===PREFIX+name);
  if(named(47,'bridge values'))return {alreadyApplied:true};
  const resolve=id=>presentation.resolve(id);

  // Move process nodes, not freehand lines: their bound connectors follow them.
  const source=resolve('sh/9sfuton2').position;
  for(const id of ['sh/cr6hg3ep','sh/dsfy9ofa']){
    const shape=resolve(id),p=shape.position;
    shape.position={...p,top:source.top+source.height/2-p.height/2};
  }

  // Nine overlapping half-size windows otherwise read as a 4x4 partition grid.
  // Emphasize the existing first window and its actual captured input, without
  // changing crop bounds or suggesting lesion/attention localization.
  const crop=resolve('sh/ojy98ji5');
  crop.line={fill:C.red,width:3,style:'solid'};
  crop.bringToFront();
  const s10=presentation.slides.items[9];
  const outline=s10.shapes.add({geometry:'rect',name:PREFIX+'detail-one capture outline',position:{left:824,top:229,width:111,height:111},fill:'none',line:{fill:C.red,width:3,style:'solid'}});
  outline.bringToFront();
  const cropLabel=text(s10,'Detail 1 highlighted',492,500,289,48,26,{color:C.red,align:'center'});
  cropLabel.name=PREFIX+'detail-one label';

  const s20=presentation.slides.items[19];
  const pairs=text(s20,'matched\nview pairs',553,555,162,67,26,{align:'center'});
  pairs.name=PREFIX+'matched-pairs caption';

  const chart=presentation.slides.items[30].charts.items[0];
  chart.dataLabels.numberFormatCode='0';
  chart.dataLabels.numberFormatSourceLinked=false;
  chart.yAxis.numberFormatCode='0';

  // Proportional fonts cannot align values reliably using repeated spaces.
  const s47=presentation.slides.items[46];
  presentation.delete(['sh/tg725szu']);
  const labels=text(s47,'Nested\nView-matched\nRelative',677,280,254,168,28);
  labels.name=PREFIX+'bridge labels';
  const values=text(s47,'90.654%\n92.647%\n92.712%',947,280,284,168,28,{align:'right'});
  values.name=PREFIX+'bridge values';
  return {changed:[9,10,20,31,47],resultValuesChanged:false};
}

export async function capture({presentation}){
  const result=await audit({presentation,input:{file:'fifty-visual-20261031.json'}});
  const values=JSON.parse(await fs.readFile(result.path,'utf8'));
  const chart=presentation.slides.items[30].charts.items[0];
  values[30].charts[0].formatReadback={dataLabels:chart.dataLabels.numberFormatCode,valueAxis:chart.yAxis.numberFormatCode};
  await fs.writeFile(result.path,JSON.stringify(values,null,2));
  return result;
}
