import { useState } from "react";
import { Badge } from "../../ui";
import { Tabs } from "../common/Tabs";
import { CodeBlock } from "./CodeBlock";
export const TOKEN_PLACEHOLDER = "<your-personal-token>";
function snippets(url: string, token: string) {
  const bearer = `Bearer ${token}`;
  return {
    inspector: {
      label: "MCP Inspector",
      help: "Run the command, then enter these values in the Inspector window.",
      code: `npx @modelcontextprotocol/inspector\n# Transport type: Streamable HTTP\n# URL: ${url}\n# Header: Authorization: ${bearer}`,
    },
    cursor: {
      label: "Cursor",
      help: "Add this to .cursor/mcp.json in your project, or to ~/.cursor/mcp.json for all projects.",
      code: JSON.stringify({ mcpServers: { "twiggy-genie": { url, headers: { Authorization: bearer } } } }, null, 2),
    },
    claude: {
      label: "Claude Desktop",
      help: "Add this to claude_desktop_config.json, then restart Claude Desktop. It uses the mcp-remote bridge to send the token.",
      code: JSON.stringify({ mcpServers: { "twiggy-genie": { command: "npx", args: ["mcp-remote", url, "--header", `Authorization: ${bearer}`] } } }, null, 2),
    },
  };
}
export function ClientTabs({ url, token }: { url: string; token: string | null }) {
  const [tab, setTab] = useState("inspector");
  const all = snippets(url, token ?? TOKEN_PLACEHOLDER);
  const current = all[tab as keyof typeof all];
  return (
    <div className="space-y-3">
      <Tabs label="Assistant client" value={tab} onChange={setTab} tabs={Object.entries(all).map(([id, s]) => ({ id, label: s.label }))} />
      <div role="tabpanel" aria-labelledby={`tab-${tab}`} className="space-y-3">
        <p className="text-sm text-stone-600">{current.help}</p>
        {token
          ? <Badge tone="success">Your new token is filled in</Badge>
          : <Badge tone="warning">Template: replace {TOKEN_PLACEHOLDER} with a token from step 1</Badge>}
        <CodeBlock label={`${current.label} setup`} code={current.code} />
      </div>
    </div>
  );
}
