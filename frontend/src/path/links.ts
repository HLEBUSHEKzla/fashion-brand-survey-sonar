import type { Hint } from './types'

/** Куди веде кнопка. Сервер каже словом («work:prices»), адресу екрана знає лише цей файл. */
export function whereTo(pid: string, n: number, to: string | null | undefined): string {
  const base = `/projects/${pid}`
  const step = `${base}/steps/${n}`
  if (!to || to === 'step' || to === 'review') return step
  if (to === 'prepare' || to === 'meeting' || to === 'summary') return `${step}/${to}`
  if (to === 'research') return `${base}/overview`
  const [kind, rest] = to.split(/:(.*)/)
  if (kind === 'step') return `${base}/steps/${rest}`
  if (kind === 'work') return `${step}/work/${rest}`
  if (kind === 'sheet') return `${step}/work/sheet:${rest}`
  if (kind === 'topic') return `${base}/steps/${rest.replace(/^t(\d+)\..*/, '$1')}/meeting?topic=${rest}`
  return step
}

export const hintLink = (pid: string, n: number, h: Hint) => whereTo(pid, n, h.to)

/** Назви робочих екранів звичайною мовою. */
export const WORK_TITLES: Record<string, string> = {
  survey: 'Анкета',
  people: 'Хто відповів',
  heard: 'Що сказали люди',
  ours: 'Хто з них наші',
  sides: 'Чого хочемо ми і чого вони',
  words: 'Чи можна вірити словам',
  links: "Що з чим пов'язане",
  portraits: 'Хто ці люди',
  over_time: 'Чи змінилися люди',
  competitors: 'Конкуренти',
  prices: 'Ціни',
  literature: 'Що кажуть дослідження',
  propositions: 'Чому саме ми',
  circle: 'Від болю до обіцянки',
  check: 'Чи це схоже на нас',
  names: 'Назви',
  numbers: 'Числа',
  money: 'Що виходить з грошима',
  plan: 'Бізнес-план одним документом',
  moodboard: 'Дошка настрою',
  items: 'Речі дропу',
  need_matrix: 'Кому потрібна кожна річ',
  combos: 'Випадкове поєднання',
  item_cards: 'Картки речей',
  matrix: 'Матриця',
  tests: 'Що вважаємо добрим зразком',
  samples: 'Зразки',
  fivefold: 'Якщо попит буде вп’ятеро більший',
  batch_ordered: 'Партія замовлена',
  material_notes: 'Особливості матеріалів',
  doubts: 'Сумніви людей',
  channels: 'Канали продажу',
  sales: 'Продажі',
  accuracy: 'Де ми помилилися',
  reviews: 'Відгуки й запити',
  grant: 'Чернетка заявки',
}

/** Таблиці, до яких повертаються на іншому кроці, ніж той, де їх завели. */
export const SHARED_SHEETS: Record<string, string> = { makers: 'Виробники', weak_rule: 'Що вважаємо слабкою річчю' }

/** Наскільки можна спиратися на висновок. Числа ставить сервер, слова для засновників лише тут. */
export const TRUST: Record<number, string> = { 1: 'поки здогад', 2: 'помітно, але цього ще мало', 3: 'можна спиратися', 4: 'підтверджено вчинками або числами' }
