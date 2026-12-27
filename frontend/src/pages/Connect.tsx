import { useState } from "react";
import type { CreatedToken } from "../api/extra";
import { ClientTabs } from "../components/connect/ClientTabs";
import { CodeBlock } from "../components/connect/CodeBlock";
import { StepCard } from "../components/connect/StepCard";
import { TokenManager } from "../components/connect/TokenManager";
import { ToolList } from "../components/connect/ToolList";
import { PageHeader } from "../ui";
export default function Connect() {
  const mcpUrl = `${window.location.origin}/mcp`;
  const [created, setCreated] = useState<CreatedToken | null>(null);
  return (
    <div className="mx-auto max-w-3xl space-y-5 p-4 lg:p-6">
      <PageHeader title="Use Twiggy from your AI assistant" description="Order food from Claude, Cursor or any tool that speaks MCP. It takes three steps." />
      <StepCard n={1} title="Create a token" description="The token tells Twiggy it's you. Treat it like a password.">
        <TokenManager created={created} onCreated={setCreated} />
      </StepCard>
      <StepCard n={2} title="Copy the MCP URL" description="This is the address your assistant connects to.">
        <CodeBlock label="MCP URL" code={mcpUrl} />
      </StepCard>
      <StepCard n={3} title="Add it to your client" description="Pick your client and paste the setup below.">
        <ClientTabs url={mcpUrl} token={created?.token ?? null} />
      </StepCard>
      <ToolList />
    </div>
  );
}
