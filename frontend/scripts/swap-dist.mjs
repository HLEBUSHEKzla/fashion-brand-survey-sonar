// Безпечна підміна збірки без перейменування теки (на Windows теку може тримати сервер або антивірус).
// 1) нові хешовані файли копіюємо поруч зі старими — уже відкриті вкладки догрузять свої chunk-и;
// 2) index.html кладемо останнім, коли всі chunk-и вже на місці;
// 3) прибираємо .dist-next.
import { cpSync, existsSync, mkdirSync, readdirSync, rmSync, statSync } from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const next = path.join(root, '.dist-next')
const dist = path.join(root, 'dist')

if (!existsSync(next)) {
  console.error('Немає .dist-next — збірка не відбулася')
  process.exit(1)
}
mkdirSync(dist, { recursive: true })

const assets = path.join(next, 'assets')
if (existsSync(assets)) cpSync(assets, path.join(dist, 'assets'), { recursive: true, force: true })

const top = readdirSync(next).filter((f) => f !== 'assets')
top.sort((a, b) => (a === 'index.html' ? 1 : b === 'index.html' ? -1 : 0))
for (const f of top) {
  const src = path.join(next, f)
  cpSync(src, path.join(dist, f), { recursive: statSync(src).isDirectory(), force: true })
}
try {
  rmSync(next, { recursive: true, force: true })
} catch {
  console.warn('Не вдалося прибрати .dist-next — приберіть вручну, на роботу це не впливає')
}
console.log('dist оновлено; старі chunk-и збережено для відкритих вкладок')
