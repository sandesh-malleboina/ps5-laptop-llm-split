# Small browser game (2D)

Files, in one folder under /home/agent/projects: index.html and game.js. No downloads and no libraries. (For 3D read web-3d.md instead.)

index.html: a <canvas id="c" width="640" height="480"></canvas>, a line of text with the controls, and <script src="game.js"></script>.

game.js:
- Keep the rules in plain functions that do not touch the page, for example newGame() and step(state, input) that return the state. Drawing and keyboard code call them.
- Loop: setInterval(tick, 110) for grid games (snake, tetris, 2048); requestAnimationFrame for smooth movement.
- Keys: arrows and WASD (call e.preventDefault() for arrows). Space pauses. Enter or R restarts.
- Draw with ctx.fillRect and ctx.fillText only (canvas 2D). Show the score, and "Game over - press Enter".
- Last lines, so node can test the rules:
  if (typeof module !== "undefined") module.exports = { newGame, step };
- Wrap page-only code in: if (typeof document !== "undefined") { ... }

Test before you show it:
1. node --check game.js
2. Write test.js: require("./game.js"), play some moves, and assert the important rules (for snake: it moves, grows when it eats, dies on a wall and on itself, cannot reverse). Run: node test.js
3. Both pass? Then: show index.html

Tell the user the controls in your last message.
