// Offline: copy notices from installed production packages named in the lockfile.
import fs from 'node:fs';
import path from 'node:path';
const dir = process.argv[2] || 'frontend';
const lock = JSON.parse(fs.readFileSync(path.join(dir, 'package-lock.json')));
const dest = path.join(dir,'dist','notices');
fs.mkdirSync(dest,{recursive:true});
const manifest = [];
for (const [key,pkg] of Object.entries(lock.packages)) {
  if (!key || pkg.dev || !fs.existsSync(path.join(dir,key))) continue;
  const names = fs.readdirSync(path.join(dir,key),{withFileTypes:true})
    .filter(f=>f.isFile() && /^(licen[cs]e|copying|notice)(?:[.-].*)?$/i.test(f.name))
    .map(f=>f.name);
  const sub = key.replaceAll('/','_');
  fs.mkdirSync(path.join(dest,sub),{recursive:true});
  for(const name of names) fs.copyFileSync(path.join(dir,key,name),path.join(dest,sub,name));
  manifest.push({package:key,version:pkg.version,declaredLicense:pkg.license || null,notices:names.map(n=>sub+'/'+n)});
}
fs.writeFileSync(path.join(dest,'packages.json'),JSON.stringify(manifest,null,2)+'\n');
console.log('Recorded installed dependency notices:',manifest.length);
