// Dev server proxy: /api on the same origin as the app, so cookies + CSRF behave like production.
// API_TARGET is set by docker compose (http://backend:8000); on the host it defaults to localhost.
export default {
  '/api': {
    target: process.env.API_TARGET ?? 'http://localhost:8000',
    secure: false,
    changeOrigin: false,
  },
};
