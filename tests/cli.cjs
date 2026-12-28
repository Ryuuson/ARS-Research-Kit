const fs = require('node:fs');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const assert = require('node:assert/strict');

const root = path.resolve(__dirname, '..');
const temp = fs.mkdtempSync(path.join(root, '.ars-test-'));
const env = {...process.env, CODEX_HOME: path.join(temp,'temporary home'), npm_config_cache:path.join(temp,'cache')};
const npm = process.env.npm_execpath;
function call(script, args, code=0, cwd=temp) {
  const out = spawnSync(process.execPath,[script,...args],{env,cwd,encoding:'utf8'});
  assert.equal(out.status,code, [script,...args,out.stdout,out.stderr].join(' '));
  return out.stdout;
}
try {
  const [pkg] = JSON.parse(call(npm,['pack','--ignore-scripts','--json','--pack-destination',temp],0,root));
  assert(!pkg.files.some(f=>/部署|入口|^tests\/|\.bat$|^\.research/.test(f.path)));
  fs.writeFileSync(path.join(temp,'package.json'),'{"private":true}');
  call(npm,['install','--offline','--ignore-scripts','--no-fund','--no-audit','./'+pkg.filename]);
  const bin = path.join(temp,'node_modules/ars-research-kit/bin/cli.cjs');
  const kit = path.join(env.CODEX_HOME,'skills/ars-research-kit');
  const marker = path.join(kit,'SKILL.md');
  const managed = path.join(temp,'node_modules/ars-research-kit/SKILL.md');
  call(bin,['install','--minimal']);
  call(bin,['doctor']);
  fs.appendFileSync(managed,'\nfixture update');
  call(bin,['check','--local'],1);
  call(bin,['update','--local']);
  assert.equal(fs.readFileSync(marker,'utf8'),fs.readFileSync(managed,'utf8'));
  assert(!fs.existsSync(path.join(env.CODEX_HOME,'tools/ars-kit/common')));
  call(bin,['init','lite']);
  assert.match(call(bin,['status']),/lite/);
  call(bin,['uninstall']);
  assert(fs.existsSync(marker));
  fs.appendFileSync(marker,'\nlocal edit');
  call(bin,['update','--local'],1);
  call(bin,['uninstall','--yes']);
  assert(fs.readFileSync(marker,'utf8').endsWith('local edit'));
  fs.copyFileSync(managed,marker);
  call(bin,['uninstall','--yes']);
  assert(!fs.existsSync(marker));
  assert(fs.existsSync(path.join(temp,'.research/research.db')));
  console.log('Packed CLI: minimal install, update, local edits and archive OK');
} finally {
  if(path.dirname(temp) === root && path.basename(temp).startsWith('.ars-test-'))
    fs.rmSync(temp,{recursive:true,force:true});
}
