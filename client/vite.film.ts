import { defineConfig } from 'vite'; import react from '@vitejs/plugin-react';
export default defineConfig({ plugins:[react()], build:{ outDir:'/tmp/work/dist_hl', emptyOutDir:true, rollupOptions:{ input:'trailer.html' } } });
