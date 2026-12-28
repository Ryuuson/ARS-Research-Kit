# Installation and updates · 安装与更新

## Choose one owner for the entry · 选择一种入口管理方式

**npm CLI** (recommended). Clone the private repository using Git credentials with read access. From the checkout run `npm install --global .` followed by `ars-research-kit install --minimal`. To avoid a global link, use `node bin/cli.cjs install --minimal` from the checkout. Node 20+ and Python 3.10+ are required. There is no registry release or automatic postinstall step.

**Skills CLI** (standalone). This is a single-skill repository. The root [SKILL.md](../SKILL.md) and its companion scripts travel together. With repository access, use the [Skills CLI](https://github.com/vercel-labs/skills) to inspect and install the entry:

```sh
npx skills add Ryuuson/ARS-Research-Kit --list
npx skills add Ryuuson/ARS-Research-Kit --skill ars-research-kit -a codex
```

This path does not run the kit installer, fetch the specialist bundle or create a Python environment. Use the installed skill directory as the script base. Manage that copy with the Skills CLI. Do not install the same entry twice.

**Windows ZIP**. Extract the complete checkout and use [install.bat](../scripts/windows/install.bat) with Python 3.10+. The wrappers call the same Python installer without requiring Node. Git is required for online updates.

推荐从已授权的仓库安装 npm CLI。仅需标准 Skill 时可选上面的 Skills CLI 命令，它不会安装上游技能与 Python 依赖。两种方式选一种即可。没有 Node 的 Windows 用户可解压完整 ZIP，使用 scripts/windows 下的脚本。

## Isolate an installation · 隔离安装

Set an absolute `CODEX_HOME` before setup to opt into an independent directory. Use the same environment for subsequent commands and the intended Codex session. `ARS_PYTHON` selects the Python executable for the CLI. No credentials belong in project files.

已有个人工作流时，建议在新的终端会话中指定独立目录。以下设置只用于当前 PowerShell 会话。

```powershell
$env:CODEX_HOME = Join-Path $HOME "ars-kit-sandbox"
ars-research-kit install --minimal
ars-research-kit doctor
```

The entry lives in `CODEX_HOME/skills/ars-research-kit`. Environments and the installation manifest live under `CODEX_HOME/tools/ars-kit`. Full setup downloads pinned GitHub sources and installs the Python requirements in [skills.lock.json](../skills.lock.json). Some Python requirements are version ranges. MATLAB, LaTeX and project-specific libraries remain user-provided. Statistics setup requires Python 3.12+.

## Upgrade · 升级

For a coordinated CLI and Codex update, run these commands in the original checkout. Review changes before applying updates.

```sh
git pull --ff-only
npm install --global .
ars-research-kit check --local
ars-research-kit update --local
ars-research-kit doctor
```

Without `--local`, check and update use Git to fetch main in a temporary directory and run that revision's Python installer. Only use a trusted remote. They do not replace the npm executable. The CLI's engine subcommand uses the engine shipped with that CLI. Prefer the coordinated path above to keep both copies aligned.

`doctor` and `check` exit with 1 on differences, missing components or errors. Inspect the output before updating. Changes to upstream HEAD alone do not trigger installation. Updates keep the saved profile. Interrupted downloads can be retried. Unmanaged skills, directory links and modified skills are preserved. A conflict at the main entry stops setup. If an optional component is preserved, inspect the difference with doctor.

建议在原仓库目录中使用上方五条命令同步升级 CLI 和 Codex 组件。省略 `--local` 会下载并执行主分支的 Python 安装器，只更新 Codex 文件。检查发现差异或错误时返回 1，请先看具体原因。更新沿用上次档位，保留手装技能、目录联接和本地修改。切换到较小档位不会主动移除已有组件。

## Removal · 卸载

```sh
ars-research-kit uninstall
ars-research-kit uninstall --yes
npm uninstall --global ars-research-kit
```

The first command previews changes. The second moves unchanged managed skill folders into dated backups below `tools/ars-kit/backups`. The last removes the global command. Python environments, installation history and project directories remain on disk.

先预览，再按需执行归档和移除命令。卸载不会删除项目、实验副本、独立 Python 环境或安装历史。
