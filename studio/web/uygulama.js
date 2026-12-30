import { toast } from './ortak.js';
import * as scenario from './senaryo.js';
import * as models from './model.js';

const pages = { scenario, models };
let modelsReady = false;

async function show(name) {
  for (const id of Object.keys(pages)) document.getElementById(id).hidden = id !== name;
  for (const b of document.querySelectorAll('#tabs button')) b.classList.toggle('on', b.dataset.page === name);
  if (name === 'models' && !modelsReady) { modelsReady = true; await models.start(); }
  else if (name === 'scenario') { await scenario.loadTypes(); scenario.refresh(); }  // yeni kaydedilen modeller listede görünsün
  else models.refresh();
}
document.getElementById('tabs').addEventListener('click', (e) => { if (e.target.dataset.page) show(e.target.dataset.page).catch((x) => toast(x.message, true)); });
addEventListener('beforeunload', (e) => { if (Object.values(pages).some((p) => p.unsaved())) e.preventDefault(); });
scenario.start().catch((e) => toast(e.message, true));
