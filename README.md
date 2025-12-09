# Pushing to cloud.ru
1. make login
2. make rebuild
3. On .env file version + 1
4. make tag
5. make push

# Update on cloud.ru
1. In Artifact Registry: copy artifact URI lorriant.cr.cloud.ru/mcp-finance-repo@sha256:aa33656d710a48bd67cd28d2dce80a01381cc09dc943bb3131e16cf75e10561d
2. In AI Agents > MCP servers: Resume
3. In AI Agents > MCP servers: Edit and paste artifact URI
4. In AI Agents > AI Agents: Resume
5. In AI Agents > AI Agents: Select MCP server ERROR
6. IF ERROR: recreate AI agent