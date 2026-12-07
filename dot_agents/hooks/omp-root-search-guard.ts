// OMP extension: block bash commands that scan /, ~ or a mounted disk.
// The rules live in root-search-guard.py, shared with the Claude, opencode and Antigravity hooks.
import { spawnSync } from "node:child_process"
import { homedir } from "node:os"
import { join } from "node:path"

const GUARD = join(homedir(), ".agents", "hooks", "root-search-guard.py")

export default function (pi: any) {
  pi.on("tool_call", async (event: any, ctx: any) => {
    if (event.toolName !== "bash") return
    const command = event.input?.command
    if (typeof command !== "string") return
    const cwd = event.input?.cwd ?? event.input?.workdir ?? ctx?.cwd ?? process.cwd()
    const r = spawnSync("python3", ["-I", GUARD, "check", "--cwd", cwd], { input: command, encoding: "utf8", timeout: 10_000 })
    if (r.status === 1) return { block: true, reason: r.stdout.trim() }
  })
}
