# Agente K: canal de fitness, salud y ciencia en Blender

| Modo traje (frame 60) | Modo **Rayos-K** (frame 230) |
|---|---|
| ![](preview_60.png) | ![](preview_230.png) |

*(Las vistas previas están hechas sin conexión a Poly Haven y con el maniquí provisional. En tu PC saldrán con el HDRI y el suelo reales.)*

## El factor diferencial: «Visión Rayos-K»
En plena explicación, la K del pecho late, el traje negro se convierte en un **holograma** y se
**encienden en verde los músculos exactos** que trabaja el ejercicio, en el orden en que se activan.
El espectador *ve* la ciencia en lugar de escucharla. Se convierte en el sello del canal: todos los
vídeos llegan a un momento «Rayos-K» (en la miniatura, en el gancho y en los Shorts).

Se controla con dos valores animables:
- **Rayos-K** (grupo de nodos `K_RayosK`): 0 = traje, 1 = holograma.
- **Activacion** (nodo dentro de cada material `K_Musculo_<zona>`): 0 a 1, una por zona
  (pectorales, abdominales, gluteos, hombros, biceps, cuadriceps, gemelos).

## Cómo usarlo
1. Guarda un .blend vacío en esta carpeta (para que las descargas se cacheen en `./polyhaven`).
2. Scripting > abrir `escena_k.py` > **Run Script**. El script descarga de Poly Haven:
   - HDRI de estudio (`studio_small_09`, o las alternativas que tiene)
   - textura PBR del suelo (`concrete_floor_worn_001`, o alternativas)
   - busca modelos de gimnasio en su catálogo; si no los encuentra, crea mancuernas procedurales.
3. Barra espaciadora: animación de 10 s de ejemplo («qué trabaja una sentadilla»:
   cuádriceps, luego glúteos y luego core).

## Tu personaje de verdad (en lugar del maniquí)
Poly Haven no tiene personajes, así que el Agente K se crea a partir de tu imagen:
1. Imagen a 3D: Tripo, Meshy o Rodin, a partir de tu PNG. Exporta en .glb.
2. Rig y animaciones gratis: sube el modelo a Mixamo (sentadilla, flexión, idle, saludo...).
3. Guárdalo como `personaje_k.glb` (o `.fbx`) junto al .blend y vuelve a ejecutar el script: lo importa solo.
4. Para el Rayos-K en tu modelo: en modo edición selecciona cada zona muscular y asígnale su
   material `K_Musculo_<zona>`. Esos materiales solo se crean con el maniquí, así que ejecuta antes el script una vez sin `personaje_k.glb`.
   El resto del cuerpo lleva `K_Traje`.

## Primer vídeo (propuesta)
**«Tu sentadilla está mal y la ciencia lo demuestra»** (8 a 10 min)
- 0:00 Gancho: K hace la sentadilla y se activa el Rayos-K. Se ve qué se enciende… y qué *no*.
- 0:30 Mito frente a lo que dicen los estudios (cita fuentes reales en pantalla, en el panel `K_PanelDato`).
- 2:00 Técnica, fase por fase, con los músculos encendiéndose.
- 6:00 Los 3 errores típicos, mostrando en Rayos-K qué zona carga mal.
- 8:30 Resumen y adelanto del siguiente («Rayos-K: el peso muerto»).

Render: EEVEE a 1080p y 30 fps; el bloom lo pone el compositor (nodo Glare).
