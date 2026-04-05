# GitHub Repo Insight MCP Server

This project implements a custom MCP (Model Context Protocol) server for Claude Desktop.

It allows Claude to analyze public GitHub repositories using the GitHub REST API. The server exposes tools for:

- summarizing a repository
- retrieving the latest release
- listing recent commits
- listing open issues
- generating a short repository health assessment

The server is containerized with Docker and integrated with Claude Desktop through the `claude_desktop_config.json` file.

## Demo

In the demo video, Claude successfully invokes the MCP server to analyze a public GitHub repository and return structured results.

## Technologies Used

- Python
- FastMCP / MCP Python SDK
- Docker / Docker Compose
- GitHub REST API
- Claude Desktop
