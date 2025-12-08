sudo docker buildx build --platform linux/amd64 -t mcp-finance . && sudo docker run --rm -p 8000:8000 -e PORT=8000 mcp-finance
