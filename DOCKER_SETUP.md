# Docker Setup for Claude Desktop Integration

## 🐳 Docker Image Built Successfully!
- **Image name**: `college-deadlines-mcp:latest`
- **Size**: ~5.3GB (includes Chrome, Node.js, Python, Playwright, VIBoot extension)
- **Features**: Complete VTOP automation with Apple reminders integration

## 🚀 Quick Setup for Claude Desktop

### Option 1: Direct Docker Command (Recommended)

Add this to your Claude Desktop configuration (`~/Library/Application Support/Claude/claude_desktop_config.json`). Note the persistent volume and `MCP_DATA_DIR` so credentials survive across calls. We rely on the image's default CMD to start the MCP server. For reliable attach, set `FAST_START=1` to minimize pre-init checks and avoid initialize timeouts:

```json
{
  "mcpServers": {
    "college-deadlines": {
      "command": "docker",
      "args": [
        "run",
        "--rm",
        "-i",
        "--env", "VTOP_USERNAME=YOUR_ACTUAL_USERNAME",
        "--env", "VTOP_PASSWORD=YOUR_ACTUAL_PASSWORD",
        "--env", "VTOP_BASE_URL=https://vtop.vit.ac.in",
        "--env", "CAPMONSTER_API_KEY=YOUR_CAPMONSTER_KEY",
        "--env", "MCP_DATA_DIR=/data",
        "--env", "FAST_START=1",
        "-v", "${HOME}/.mcp/college-deadlines:/data",
        "college-deadlines-mcp:latest"
      ]
    }
  }
}
```

**Replace `YOUR_ACTUAL_USERNAME` and `YOUR_ACTUAL_PASSWORD` with your real VTOP credentials.**

### Option 2: Docker Compose (Alternative)

1. Copy your `.env` file with credentials:
   ```bash
   cp .env /path/to/persistent/location/.env
   ```

2. Run with Docker Compose (persists credentials automatically):
   ```bash
   docker-compose up -d
   ```

3. Configure Claude Desktop to connect to the running container.

### Option 3: Docker MCP Gateway (Advanced)

If you have Docker MCP Gateway installed:

```bash
docker run -d \
  --name mcp-gateway \
  -p 8080:8080 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v $(pwd)/mcp_gateway_config.json:/app/config.json \
  docker/mcp-gateway
```

## 🧪 Testing the Container

Test the container works (using image default CMD):

```bash
docker run --rm \
  -e VTOP_USERNAME="your_username" \
  -e VTOP_PASSWORD="your_password" \
  -e CAPMONSTER_API_KEY="your_capmonster_key" \
  -e MCP_DATA_DIR=/data \
  -e FAST_START=1 \
  -v "$HOME/.mcp/college-deadlines:/data" \
  college-deadlines-mcp:latest \
  python3 -c "
import asyncio
from college_deadlines_server import fetch_digital_assignments
async def test():
    result = await fetch_digital_assignments()
    print(result)
asyncio.run(test())
"
```

## 🍎 Apple Reminders on macOS

For Apple reminders to work in Docker:
- The container runs with necessary permissions
- AppleScript commands are executed from within the container
- Reminders will appear in your default Reminders list

## 📋 Available MCP Tools

Once connected to Claude Desktop, you can use:

- **`fetch_digital_assignments`** - Complete automation: login, navigate, extract, create reminders
- **`due_today`** - Show assignments due today
- **`list_all_assignments`** - Display all assignments
- **`set_credentials`** - Update stored credentials
- **`create_reminders_batch`** - Manual reminder creation

## 🔧 Troubleshooting

### Container won't start
```bash
docker logs college-deadlines-mcp
```

### Check environment variables
```bash
docker run --rm college-deadlines-mcp:latest env | grep VTOP
```

### Test Node.js automation directly
```bash
docker run --rm -it college-deadlines-mcp:latest node vtop_assignments_automation.js
```

## 🎯 Usage in Claude Desktop

After setup, simply ask Claude:
- "Check my VTOP assignments"
- "What assignments are due today?"
- "Create reminders for my urgent assignments"

The automation will run completely in the background with no manual intervention required!

## 🚨 Security Note

Your VTOP credentials are passed as environment variables. Make sure:
- Don't share the Docker image with embedded credentials
- Use proper environment variable management
- Consider using Docker secrets for production deployments
