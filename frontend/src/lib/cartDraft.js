/**
 * Keeps a guest's ticket selection while they log in or sign up, so they don't have to pick again.
 *
 * sessionStorage (not localStorage) on purpose: the draft belongs to this tab and disappears when it closes.
 * Only one draft is kept at a time; it is tied to the event it was made for.
 */
const CART_DRAFT_KEY = 'tickethub.cartDraft'

/** Save the selection for `eventId`. `quantities` maps ticketTypeId -> quantity. */
export function saveCartDraft(eventId, { quantities, promoInput }) {
  const draft = { eventId: String(eventId), quantities, promoInput }
  sessionStorage.setItem(CART_DRAFT_KEY, JSON.stringify(draft))
}

/** Return the saved selection for `eventId`, or null. Does not delete it (see clearCartDraft). */
export function readCartDraft(eventId) {
  try {
    const draft = JSON.parse(sessionStorage.getItem(CART_DRAFT_KEY))
    return draft?.eventId === String(eventId) ? draft : null
  } catch {
    // Corrupted or hand-edited value: ignore it rather than break the page.
    return null
  }
}

export function clearCartDraft() {
  sessionStorage.removeItem(CART_DRAFT_KEY)
}
