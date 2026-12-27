# Connecting MCP clients to Twiggy

MCP endpoint: `https://<host>/mcp` (local: `http://localhost:8000/mcp`), Streamable HTTP, stateless.
Every request needs `Authorization: Bearer <token>`. Missing or invalid token returns `401` with `WWW-Authenticate: Bearer`.

## 1. Get a token

Either use the "Connect your AI assistant" page in the web app (Personal token), or create a fresh test user:

```bash
curl -s -X POST http://localhost:8000/api/eval/token \
  -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
# {"token":"..."}
```

## 2. MCP Inspector CLI (VERIFIED, 26 Dec)

Run inside a Node container, so Node is not needed on the host. From a container, the host is `host.docker.internal`.
Replace the URL with the live link (and drop `--add-host`) for the deployed app.

```bash
T=<token>
inspect() {
  docker run --rm --add-host=host.docker.internal:host-gateway node:22-alpine \
    npx -y @modelcontextprotocol/inspector --cli http://host.docker.internal:8000/mcp \
    --transport http --header "Authorization: Bearer $T" "$@"
}

inspect --method tools/list
inspect --method tools/call --tool-name search_restaurants --tool-arg query=biryani --tool-arg limit=1
inspect --method tools/call --tool-name add_to_cart --tool-arg dish_id=D0769 --tool-arg quantity=2
inspect --method tools/call --tool-name view_cart
inspect --method tools/call --tool-name preview_order        # returns confirmation_id
inspect --method tools/call --tool-name place_order --tool-arg confirmation_id=<id from preview>
inspect --method tools/call --tool-name track_order          # no id: lists active orders
```

Result of the verified run: all 8 tools listed with input and output schemas; the full flow
search, add, view, preview, place, track succeeded; the order was created as `PLACED`.
`query=biryani` also matches restaurant names (e.g. "Biryani Express 31").

Without the header, the server answers `401` (checked with curl). The Inspector CLI then
reports `auth_required` because it tries an OAuth flow, which Twiggy does not offer:

```bash
curl -i -X POST http://localhost:8000/mcp -H 'content-type: application/json' \
  -H 'accept: application/json, text/event-stream' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
# HTTP/1.1 401 Unauthorized  www-authenticate: Bearer
```

### Tool errors
Tool errors are MCP results with `isError: true`. The machine-readable error is JSON in the text content
and there is no `structuredContent`, so strict clients (the Inspector CLI) do not try to validate it against the output schema:
```bash
inspect --method tools/call --tool-name place_order --tool-arg confirmation_id=conf_bogus
# {"content":[{"type":"text","text":"{\"error\": {\"code\": \"CONFIRMATION_NOT_FOUND\", \"message\": ..., \"details\": {}, \"hint\": ...}}"}],"isError":true}
```
Successful results keep typed `structuredContent` plus a one-line text summary.
## 3. mcp-remote bridge (VERIFIED, 26 Dec)

`mcp-remote` turns the remote server into a stdio server. Verified by piping `initialize` and `tools/list`
through it; it returned server `twiggy` and the 8 tools.

```bash
docker run -i --rm --add-host=host.docker.internal:host-gateway node:22-alpine \
  npx -y mcp-remote http://host.docker.internal:8000/mcp --allow-http --header "Authorization: Bearer $T"
```

`--allow-http` is only needed for plain `http://` URLs; do not use it with the https live link.

## 4. Claude Desktop (UNTESTED template, cannot run here)

`claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`).
Requires Node on that machine. Based on the verified `mcp-remote` command above.

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "https://<live-host>/mcp",
               "--header", "Authorization: Bearer ${TWIGGY_TOKEN}"],
      "env": { "TWIGGY_TOKEN": "<token>" }
    }
  }
}
```

The token goes in `env` so the argument contains no space (a known problem with spaces in `args` on Windows).
Restart Claude Desktop after editing. Claude asks for approval before `place_order` and `cancel_order`, which carry the destructive hint.

## 5. Cursor (UNTESTED template, cannot run here)

`~/.cursor/mcp.json` (or `.cursor/mcp.json` in a project):

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "https://<live-host>/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

## 6. Stop the local stack

```bash
docker compose down        # keeps the pgdata volume
```
