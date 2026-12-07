// Block bash commands that scan /, ~ or a mounted disk.
// The rules live in ~/.agents/hooks/root-search-guard.py, shared with the Claude, OMP and Antigravity hooks.
import { Plugin } from "@opencode/plugin"
import { spawnSync } from "node:child_process"
import { homedir } from "node:os"
import { join } from "node:path"

const GUARD = join(homedir(), ".agents", "hooks", "root-search-guard.py")

function shellQuote(s: string) {
  return `'${s.replace(/'/g, `'\\''`)}'`
}

export default Plugin.define({
  id: "root-search-guard",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", (event) => {
      if (event.tool !== "shell" && event.tool !== "bash") return
      const input = event.input as { command?: string; workdir?: string; cwd?: string } | undefined
      if (!input || typeof input.command !== "string") return
      const cwd = input.workdir ?? input.cwd ?? process.cwd()
      const r = spawnSync("python3", ["-I", GUARD, "check", "--cwd", cwd], { input: input.command, encoding: "utf8", timeout: 10_000 })
      if (r.status !== 1) return
      // Replace the command so the tool reports the reason and fails without scanning.
      input.command = `printf '%s\\n' ${shellQuote(r.stdout.trim())} >&2; exit 2`
    })
  },
})
