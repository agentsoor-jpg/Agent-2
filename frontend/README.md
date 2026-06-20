# Agent OS Frontend

Mobile-first web interface for AI Engineering OS.

## Features

- Mobile-first design with bottom tab navigation
- Real-time agent monitoring
- File tree viewer
- Code editor
- Terminal emulator
- System metrics dashboard

## Development

```bash
npm install
npm run dev
```

## Build

```bash
npm run build
```

Output is in `build/` directory.

## Deployment to Render

1. Create a new Static Site on Render
2. Connect your GitHub repository
3. Set build command: `npm install && npm run build`
4. Set publish directory: `build`
5. Add environment variable:
   - `VITE_API_BASE_URL`: URL of your backend API

## API Configuration

The frontend expects these API endpoints:
- `GET /health` - Server health check
- `GET /agents/status` - Agent state
- `POST /workflows/{type}` - Create workflow
- `GET /files` - Project files
- `GET /memory/projects` - Project list
