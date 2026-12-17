import { createGameServer } from './app.ts';

const PORT = Number(process.env.PORT ?? 3001);
const { http } = createGameServer();

http.listen(PORT, () => {
  console.log(`Game of the Generals server on http://localhost:${PORT}`);
});
