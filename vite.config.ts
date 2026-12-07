import { defineConfig, type Plugin } from 'vite';
import { readFileSync, readdirSync, existsSync, statSync, cpSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, resolve, normalize, extname } from 'node:path';

const ROOT = import.meta.dirname;
const GAMES = join(ROOT, 'games');

const MIME: Record<string, string> = {
  '.json': 'application/json', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.wav': 'audio/wav',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml',
};

/** Liste des jeux (pour la page d'accueil du lecteur). */
function gamesIndex() {
  if (!existsSync(GAMES)) return [];
  return readdirSync(GAMES)
    .filter((d) => existsSync(join(GAMES, d, 'scenario.json')))
    .map((slug) => {
      try {
        const sc = JSON.parse(readFileSync(join(GAMES, slug, 'scenario.json'), 'utf8'));
        return { slug, title: sc.game.title, tagline: sc.game.tagline, players: sc.game.players, durationMin: sc.game.durationMin, age: sc.game.age };
      } catch {
        return null;
      }
    })
    .filter(Boolean);
}

/** Sert games/ sous /games/ en dev, et le copie dans dist/ au build (sans les .snapshots, ni les .md et gen.py de travail). */
function gamesPlugin(): Plugin {
  let outDir = '';
  return {
    name: 'rdj-games',
    configResolved(c) { outDir = c.build.outDir; },
    configureServer(server) {
      server.watcher.add(GAMES);
      server.middlewares.use('/games', (req, res, next) => {
        const url = decodeURIComponent((req.url ?? '/').split('?')[0]);
        if (url === '/index.json') {
          res.setHeader('Content-Type', 'application/json');
          res.setHeader('Cache-Control', 'no-store');
          res.end(JSON.stringify(gamesIndex()));
          return;
        }
        const file = normalize(join(GAMES, url));
        if (!file.startsWith(GAMES) || !existsSync(file) || !statSync(file).isFile()) return next();
        res.setHeader('Content-Type', MIME[extname(file)] ?? 'application/octet-stream');
        res.setHeader('Cache-Control', 'no-store');
        res.end(readFileSync(file));
      });
    },
    closeBundle() {
      const dest = join(outDir, 'games');
      mkdirSync(dest, { recursive: true });
      // Visuels en test privé (game.artRights = "test") : jamais publiés, le lecteur retombe sur le dessin abstrait.
      const testArt = readdirSync(GAMES).filter((slug) => {
        const f = join(GAMES, slug, 'scenario.json');
        return existsSync(f) && JSON.parse(readFileSync(f, 'utf8')).game?.artRights === 'test';
      }).map((slug) => join(GAMES, slug, 'images'));
      for (const d of testArt) console.warn(`visuels en test privé non publiés : ${d}`);
      cpSync(GAMES, dest, { recursive: true, filter: (src) => !src.includes('.snapshots') && !src.endsWith('.md') && !src.endsWith('.py')
        && !testArt.some((d) => src === d || src.startsWith(d + '/')) });
      writeFileSync(join(dest, 'index.json'), JSON.stringify(gamesIndex()));
    },
  };
}

export default defineConfig({
  root: join(ROOT, 'player'),
  base: './',
  plugins: [gamesPlugin()],
  server: { host: true, port: Number(process.env.PORT ?? 5173), strictPort: true },
  preview: { host: true, port: Number(process.env.PORT ?? 4173) },
  build: { outDir: resolve(ROOT, 'dist'), emptyOutDir: true },
});
