# Lo que viene de terceros

| Qué | De dónde | Licencia |
|---|---|---|
| Las skills de HyperFrames que usa el editor (`.agents/skills/` y `.claude/skills/`, todas menos `editar-reel` y `definir-estilo`; la lista está en `skills-lock.json`) | github.com/heygen-com/hyperframes | Apache 2.0 (`LICENCIAS/hyperframes-apache-2.0.txt`) |
| Los efectos de sonido de `composicion/assets/sfx/` (5 de los que trae HyperFrames; `CREDITS.md` es el de HyperFrames y nombra el juego completo) | Pixabay, vía heygen-com/hyperframes | Licencia de contenido de Pixabay: se usan dentro de tus videos, no se venden ni se reparten sueltos |
| `composicion/assets/gsap.min.js` (animaciones) | GreenSock (gsap.com) | GSAP Standard License, sin cargo: https://gsap.com/standard-license |
| La tipografía Bricolage Grotesque (`composicion/assets/fonts/`) | Google Fonts | SIL Open Font License (`BricolageGrotesque-OFL.txt`) |
| La textura `composicion/assets/img/textura-placas.jpg` | Generada con inteligencia artificial (fal.ai, flux schnell) para este editor | Uso libre dentro de tus videos |
| Playwright, HyperFrames y las demás dependencias de Node | npm (se instalan con `npm install`) | La de cada paquete |

Las skills de HyperFrames se copian tal cual, en inglés. Para traer una versión más nueva, o las que no vienen
(explicativos sin cara, presentaciones, lanzamientos de producto y otras): `npx skills add heygen-com/hyperframes`.
