# Changelog

## 0.1.0 - 2027-03-08

### Added

- `invoice-triage` skill: the six AP triage rules, the TypeScript and Python tools, the text report and the `--json` output, with parity and rules-sheet tests.
- `ap-triage` skill: the Monday report in a fixed shape, with every number copied from `invoice-triage`.
- `due-by-friday` skill: the open invoices due by a cutoff date, with the count and total from `npm run due`.
- The `apdata` connector: a stdio filesystem server pinned to `@modelcontextprotocol/server-filesystem@2.1.0`, reading `./data` in `plugin/mcp.json` and `${user_config.data_folder}` in `plugin/.mcp.json`.
- Core and Claude plugin manifests at `plugin/plugin.json` and `plugin/.claude-plugin/plugin.json`, version `0.1.0`.

### Security

- The connector's write tools are denied in `.claude/settings.json`: `mcp__plugin_brightline-ap_apdata__write_file`, `mcp__plugin_brightline-ap_apdata__edit_file`, `mcp__plugin_brightline-ap_apdata__create_directory` and `mcp__plugin_brightline-ap_apdata__move_file`.
- `Edit(/data/**)` is also denied, so the AP data folder stays read-only.
