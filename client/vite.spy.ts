import { defineConfig } from 'vite'; export default defineConfig({ build:{ outDir:'/tmp/work/dist_spy', emptyOutDir:true, copyPublicDir:false, rollupOptions:{ input:'spy.html' } } });
