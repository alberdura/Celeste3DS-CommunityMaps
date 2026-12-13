# Celeste 3DS — Community Maps Hub

Official community level hub for **Celeste 3DS** (maintained by `alberdura`), powered 100% by GitHub Issues, Pull Requests, GitHub Actions, and GitHub Pages.

- **Web Map Editor / Editor Web de Mapas:** https://alberdura.github.io/Celeste3DS-MapEditor/
- **Web Catalog / Catálogo Web:** https://alberdura.github.io/Celeste3DS-CommunityMaps/
- **3DS Index (`catalog.tsv`):** https://alberdura.github.io/Celeste3DS-CommunityMaps/catalog.tsv
- **Celeste 3DS Releases (`.3dsx` / `.cia`):** https://github.com/alberdura/Celeste3DS-releases

---

## Screenshots / Capturas

### Community Maps Running on Nintendo 3DS / Mapas de Comunidad en Nintendo 3DS

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/3ds_custom_1.png" width="280" alt="Community level dw_01_summit_well running on Nintendo 3DS" />
      <br />
      <sub><code>downwell_demo_map</code> (<code>dw_01_summit_well</code>) running on Nintendo 3DS / <i>Jugando en consola real</i></sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/3ds_custom_2.png" width="280" alt="Community level dw_06_gran vertical shaft on Nintendo 3DS" />
      <br />
      <sub><code>downwell_demo_map</code> (<code>dw_06_gran</code>) with live bottom-screen minimap / <i>Minimapa y progreso en vivo</i></sub>
    </td>
  </tr>
</table>

### Design & Publish with the Web Map Editor / Crea y Publica con el Editor Web

> Build custom levels directly in your browser at **[alberdura.github.io/Celeste3DS-MapEditor](https://alberdura.github.io/Celeste3DS-MapEditor/)** and submit `.zip` packages in two clicks! / *¡Diseña tus mapas desde el navegador y envíalos en `.zip` en dos clics!*

<table>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/editor_1.png" width="290" alt="Web Map Editor multi-room canvas" />
      <br />
      <sub><b>2D Canvas &amp; 3DS Frame</b><br /><code>320×180</code> guide &amp; live tiles</sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/editor_2.png" width="290" alt="Room & Respawn Node Connector" />
      <br />
      <sub><b>Room Node Connector</b><br />Custom exits &amp; respawns</sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/editor_3.png" width="290" alt="Bilingual Spanish/English UI & PWA" />
      <br />
      <sub><b>Bilingual UI &amp; PWA</b><br />ES/EN &amp; IndexedDB cache</sub>
    </td>
  </tr>
</table>

---

## English

### How to Submit a Map
1. Open the **[Celeste 3DS Web Map Editor](https://alberdura.github.io/Celeste3DS-MapEditor/)** and build your level (make sure it has at least 1 room, 1 Player Spawn, and size `<= 512 KB`).
2. Click **Publish to Community** in the top bar, fill in your author name and difficulty, and click **Download .zip & Open Submission**.
3. Drag & drop the downloaded `.zip` (containing your single `.c3map`) into the GitHub issue box and submit.
4. GitHub Actions validates your `.c3map` automatically and opens a Pull Request. Once merged, your level appears live in the catalog!

### How to Download & Play on Nintendo 3DS
1. Launch **Celeste 3DS** with Wi-Fi enabled.
2. Go to **Custom Maps** in the main menu and press **L / R** to switch to the **COMMUNITY** tab.
3. Select any level and press **A** to download it directly to `sdmc:/3ds/celeste3ds/custom_maps/` and play.

---

## Español

### Cómo enviar un mapa
1. Abre el **[Editor Web de Mapas de Celeste 3DS](https://alberdura.github.io/Celeste3DS-MapEditor/)** y crea tu nivel (asegúrate de incluir al menos 1 sala, 1 *Player Spawn* y tamaño `<= 512 KB`).
2. Pulsa **Publicar en Comunidad** en la barra superior, escribe tu nombre de autor y dificultad, y haz clic en **Descargar .zip y abrir envío**.
3. Arrastra el archivo `.zip` descargado (con un único `.c3map`) al cuadro del Issue en GitHub y pulsa *Submit*.
4. GitHub Actions validará tu `.c3map` automáticamente y abrirá un Pull Request. Al aprobarlo, aparecerá en el catálogo.

### Cómo descargarlo y jugar en Nintendo 3DS
1. Abre **Celeste 3DS** con el Wi-Fi activado.
2. Entra en **Mapas Custom** y pulsa **L / R** para cambiar a la pestaña **COMUNIDAD**.
3. Elige cualquier nivel y pulsa **A** para descargarlo en `sdmc:/3ds/celeste3ds/custom_maps/` y jugar al instante.

---

## Rules / Normas
- Only compiled `.c3map` v4 custom levels (`<= 512 KB`) are accepted.
- **Zero copyrighted Celeste assets** (`.bin`, `.data`, `.meta`, `.bank`, `.png` game sprites) or engine source files are allowed.
