import type { ComponentType } from 'react'
import { CheckText, Circle, Doubts, Names, Propositions } from './brand'
import { BatchOrdered, Combos, Fivefold, ItemCards, Items, ListCost, MaterialNotes, Matrix, Moodboard, NeedMatrix, Quantity, Samples, Tests } from './collection'
import type { BlockProps } from './kit'
import { Assumptions, Heard, Literature } from './evidence'
import { Competitors, Prices } from './market'
import { ChannelsLeft, Funding, Grant, Money, Numbers, Plan } from './money'
import { Ours, Sides } from './ours'
import { Archetypes, ClientPath, Groups, Links, OverTime, People, Portraits, Survey, Words } from './research'
import { Accuracy, Reviews, Sales } from './sales'

/** Ім'я з шаблону кроку → блок. Ті самі блоки стоять і на робочому екрані, і в темі зустрічі. */
const BLOCKS: Record<string, ComponentType<BlockProps>> = {
  survey: Survey,
  people: People,
  groups: Groups,
  ours: Ours,
  sides: Sides,
  words: Words,
  links: Links,
  portraits: Portraits,
  over_time: OverTime,
  client_path: ClientPath,
  heard: Heard,
  assumptions: Assumptions,
  archetypes: Archetypes,
  competitors: Competitors,
  prices: Prices,
  literature: Literature,
  propositions: Propositions,
  circle: Circle,
  check: CheckText,
  names: Names,
  doubts: Doubts,
  numbers: Numbers,
  money: Money,
  plan: Plan,
  funding: Funding,
  grant: Grant,
  channels: ChannelsLeft,
  moodboard: Moodboard,
  items: Items,
  list_cost: ListCost,
  need_matrix: NeedMatrix,
  combos: Combos,
  item_cards: ItemCards,
  quantity: Quantity,
  matrix: Matrix,
  tests: Tests,
  samples: Samples,
  fivefold: Fivefold,
  batch_ordered: BatchOrdered,
  material_notes: MaterialNotes,
  sales: Sales,
  accuracy: Accuracy,
  reviews: Reviews,
}

export const hasBlock = (name: string | null | undefined): name is string => !!name && name.split(':')[0] in BLOCKS

export function Block({ name, ...props }: { name: string } & BlockProps) {
  const View = BLOCKS[name.split(':')[0]]
  return View ? <View {...props} /> : null
}
