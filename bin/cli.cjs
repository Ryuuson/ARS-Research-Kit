#!/usr/bin/env node
'use strict';
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
const fs = require('node:fs');
const root = path.resolve(__dirname, '..');
const pkg = require('../package.json');
const [cmd, ...args] = process.argv.slice(2);
const win = process.platform === 'win32';
const home = process.env.CODEX_HOME || path.join(os.homedir(), '.codex');
const managed = path.join(home, 'tools', 'ars-kit', 'common', win ? 'Scripts/python.exe' : 'bin/python');

if (['-v','--version'].includes(cmd)) {
  console.log(pkg.version);
  process.exit(0);
}
if (!cmd || ['help','--help','-h'].includes(cmd)) {
  console.log(`ars-research-kit ${pkg.version}
  install [--minimal|--full|--stats]    Default: full
  doctor                               Inspect this installation offline
  check [--local]                      Compare with main or this package
  update [--local]                     Apply the selected version, keep profile
  uninstall [--yes]                    Preview or archive managed skills
  engine [--root DIR] COMMAND ...      Run the bundled research engine
  init lite|full  /  status  /  next   Project shortcuts
Set CODEX_HOME for the installation target and ARS_PYTHON for the interpreter.`);
  process.exit(0);
}
let file = 'install.py';
let argv = [cmd, ...args];
if (['engine','init','status','next'].includes(cmd)) {
  file = 'ars.py';
  if (cmd === 'engine') argv = args;
} else if (cmd === 'test-engine' && fs.existsSync(path.join(root,'tests/test_engine.py'))) {
  file = 'tests/test_engine.py';
  argv = [];
} else if (!['install','doctor','check','update','uninstall'].includes(cmd)) {
  console.error('Unknown command. Run ars-research-kit --help.');
  process.exit(2);
}
const candidates = process.env.ARS_PYTHON ? [[process.env.ARS_PYTHON]] :
  [...(file === 'ars.py' && fs.existsSync(managed) ? [[managed]] : []),
   ...(win ? [['py','-3'],['python']] : [['python3'],['python']])];
const python = candidates.find(([exe,...prefix]) =>
  spawnSync(exe, [...prefix,'-c','import sys; sys.exit(sys.version_info < (3,10))'],
            {stdio:'ignore'}).status === 0);
if (!python) {
  console.error('Python 3.10+ required. Set ARS_PYTHON to a Python executable.');
  process.exit(1);
}
const [exe, ...prefix] = python;
const result = spawnSync(exe, [...prefix,'-B','-X','utf8',path.join(root,file), ...argv],
                         {stdio:'inherit'});
if (result.error) console.error(result.error.message);
process.exitCode = result.status ?? 1;
