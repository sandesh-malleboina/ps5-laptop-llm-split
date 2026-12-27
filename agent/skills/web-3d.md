# Small 3D browser game (three.js)

The user's browser draws 3D with the laptop's small built-in graphics. Light scenes run at 60 frames a second, heavy ones do not. Keep it light.

Files, in one folder under /home/agent/projects:
- three.min.js: copy it, do not download it:  cp /home/agent/skills/lib/three.min.js .
  (three.js r128, gives the global THREE. No import statements, no CDN.)
- rules.js: the game rules as plain functions with numbers only, no THREE and no page code. Last line:
  if (typeof module !== "undefined") module.exports = { ...your functions };
- game.js: drawing and keys. It uses THREE and the functions from rules.js.
- index.html: loads three.min.js, rules.js, game.js in that order, and shows the controls as text.

A light scene:
- const renderer = new THREE.WebGLRenderer({ antialias: false }); renderer.setPixelRatio(1);
- Boxes, spheres and planes. MeshLambertMaterial or MeshBasicMaterial. One AmbientLight, one DirectionalLight.
- No shadows, no post-processing, no image files, fewer than about 200 objects.
- On window resize: camera.aspect, camera.updateProjectionMatrix(), renderer.setSize.
- Loop with requestAnimationFrame; move things by elapsed time (clock.getDelta()), not per frame.

Build in small checked steps, never one huge file (keep every file under 300 lines):
1. rules.js and test.js (require("./rules.js"), assert the rules). Run: node test.js
2. game.js with scene, camera, player and controls. Run: node --check game.js
3. Enemies or obstacles, score, game over, restart. Check again.
4. show index.html

Tell the user the controls in your last message.
