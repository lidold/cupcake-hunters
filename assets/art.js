// Hand-drawn-style cupcake. `crown` adds the first-place crown in place of the cherry.
const FROSTING = { pink: '#F8C8DC', lavender: '#DCC6F7', gold: '#FFD98E', cream: '#FFF8F0' };
const WRAPPER = { pink: '#A78BFA', lavender: '#F8C8DC', gold: '#F8C8DC', cream: '#DCC6F7' };

export function cupcake(colour = 'pink', crown = false) {
  const top = crown
    ? '<path d="M43 20 40 1l11 8 9-11 9 11 11-8-3 19q-17 5-34 0Z" fill="#FFD98E"/>'
    : '<circle cx="60" cy="12" r="7.500" fill="#F07FA8"/><path d="M61 5q2-7 9-8"/>';
  return `<svg class="cupcake" viewBox="0 -6 120 134" aria-hidden="true" focusable="false" fill="none" stroke="#5B416B" stroke-width="2.800" stroke-linecap="round" stroke-linejoin="round">
    <path d="M27 72 37 115q2 9 10 9 13 2 26 0 8 0 10-9l10-43Z" fill="${WRAPPER[colour]}"/>
    <path d="m40 80 5 41M80 80l-5 41" stroke-opacity=".28"/>
    <path d="M20 75C9 66 14 54 27 54c-3-10 5-18 16-17 2-12 9-19 17-21 8 2 15 9 17 21 11-1 19 7 16 17 13 0 18 12 7 21-7 6-15 5-20 0-6 7-14 7-20 1-6 6-14 6-20-1-5 5-13 6-20 0Z" fill="${FROSTING[colour]}"/>
    <path d="M34 55q24 9 48-2M47 38q13 5 27-2" stroke-opacity=".32"/>
    <path d="m31 65 4-3m17-17 4 2m15 0 3-3m9 21 4 2M58 65l4-2" stroke="#A78BFA" stroke-width="3.600"/>
    ${top}
    <circle cx="51" cy="95" r="2.600" fill="#5B416B" stroke="none"/><circle cx="69" cy="95" r="2.600" fill="#5B416B" stroke="none"/>
    <path d="M56 99q4 5 8 0"/><g fill="#F07FA8" fill-opacity=".55" stroke="none"><ellipse cx="45" cy="101" rx="4" ry="2.500"/><ellipse cx="75" cy="101" rx="4" ry="2.500"/></g></svg>`;
}
