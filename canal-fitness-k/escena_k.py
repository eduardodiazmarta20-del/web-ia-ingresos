"""
Escena del Agente K para el canal de fitness / salud / ciencia.

Uso (Blender 4.2+ / 5.x):
  - Abre Blender > pestaña Scripting > abre este archivo > Run Script.
  - O por consola:  blender -b -P escena_k.py -- /ruta/escena_k.blend

Qué hace:
  1. Descarga de Poly Haven (api.polyhaven.com) un HDRI de estudio, una textura
     de suelo y busca modelos de gimnasio. Todo se cachea en ./polyhaven
     (o ~/polyhaven_k si el .blend no está guardado). Si no hay internet,
     usa materiales procedurales y la escena sale igual.
  2. Si existe personaje_k.glb (o .fbx) junto al .blend, lo importa.
     Si no, crea un maniquí del Agente K hecho por zonas musculares.
  3. Monta el FACTOR DIFERENCIAL: "Visión Rayos-K". El traje negro se vuelve
     holograma y se encienden en verde los músculos que trabaja cada ejercicio.
     Se controla con 2 valores animables:
        - Nodo de grupo "K_RayosK" > valor "Rayos-K" (0 = traje, 1 = rayos X)
        - En cada material K_Musculo_<zona> > nodo "Activacion" (0..1)
  4. Luces cinematográficas (rim verde), niebla volumétrica, cámara con
     desenfoque y una animación de 10 s de ejemplo: "qué trabaja una sentadilla".
"""
import bpy, json, math, os, sys, urllib.request

UA = {"User-Agent": "K-SceneBuilder/1.0 (Blender script)"}  # Poly Haven pide identificar la app
API = "https://api.polyhaven.com"
RES = "2k"
VERDE = (0.05, 1.0, 0.25, 1.0)

HDRIS = ["studio_small_09", "studio_small_08", "brown_photostudio_02"]
SUELOS = ["concrete_floor_worn_001", "concrete_floor_02", "asphalt_02"]
MODELOS_KEYWORDS = ["dumbbell", "kettlebell", "barbell", "weight plate", "gym"]

# ---------------------------------------------------------------- utilidades
def cache_dir():
    base = bpy.path.abspath("//polyhaven") if bpy.data.filepath else os.path.expanduser("~/polyhaven_k")
    os.makedirs(base, exist_ok=True)
    return base

def ph_json(path):
    with urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=20) as r:
        return json.load(r)

def download(url, dest):
    if not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(dest, "wb") as f:
            f.write(r.read())
    return dest

def first_ok(ids, fn):
    for i in ids:
        try:
            return fn(i)
        except Exception as e:
            print(f"[PolyHaven] {i} no disponible: {e}")
    return None

def node(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n

def key(sock, frame, value):
    sock.default_value = value
    sock.keyframe_insert("default_value", frame=frame)

# ---------------------------------------------------------------- limpieza
def limpiar():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, 300
    sc.render.fps = 30
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            pass
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("volumetric_tile_size", "4")):
        try:
            setattr(sc.eevee, attr, val)
        except Exception:
            pass
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Punchy"
    except Exception:
        pass

# ---------------------------------------------------------------- mundo / HDRI
def mundo():
    w = bpy.data.worlds.get("K_World") or bpy.data.worlds.new("K_World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputWorld", (600, 0))
    bg = node(nt, "ShaderNodeBackground", (100, 100), Strength=0.35)

    def get_hdri(i):
        url = ph_json(f"/files/{i}")["hdri"][RES]["hdr"]["url"]
        return download(url, os.path.join(cache_dir(), "hdri", os.path.basename(url)))

    path = first_ok(HDRIS, get_hdri)
    if path:
        env = node(nt, "ShaderNodeTexEnvironment", (-200, 100))
        env.image = bpy.data.images.load(path, check_existing=True)
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.02, 0.025, 0.03, 1)

    # La cámara ve un fondo casi negro; el HDRI solo ilumina y se refleja.
    oscuro = node(nt, "ShaderNodeBackground", (100, -60), Color=(0.004, 0.006, 0.006, 1), Strength=1.0)
    lp = node(nt, "ShaderNodeLightPath", (100, 300))
    mix = node(nt, "ShaderNodeMixShader", (350, 50))
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(oscuro.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    # Niebla de laboratorio para que se vean los haces de luz
    vol = node(nt, "ShaderNodeVolumePrincipled", (350, -200), Density=0.006)
    nt.links.new(vol.outputs[0], out.inputs["Volume"])

# ---------------------------------------------------------------- suelo
def mat_suelo():
    m = bpy.data.materials.new("K_Suelo")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.35

    def get_tex(i):
        files = ph_json(f"/files/{i}")
        paths = {}
        for mapa in ("Diffuse", "nor_gl", "Rough"):
            url = files[mapa][RES]["jpg"]["url"]
            paths[mapa] = download(url, os.path.join(cache_dir(), "tex", i, os.path.basename(url)))
        return paths

    tex = first_ok(SUELOS, get_tex)
    if tex:
        coord = node(nt, "ShaderNodeTexCoord", (-1100, 0))
        mapping = node(nt, "ShaderNodeMapping", (-900, 0))
        mapping.inputs["Scale"].default_value = (6, 6, 6)
        nt.links.new(coord.outputs["UV"], mapping.inputs["Vector"])

        def img(mapa, y, color=True):
            t = node(nt, "ShaderNodeTexImage", (-600, y))
            t.image = bpy.data.images.load(tex[mapa], check_existing=True)
            if not color:
                t.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mapping.outputs[0], t.inputs["Vector"])
            return t

        dif = img("Diffuse", 300)
        oscurecer = node(nt, "ShaderNodeHueSaturation", (-300, 300), Value=0.35)  # suelo oscuro, que brille el personaje
        nt.links.new(dif.outputs["Color"], oscurecer.inputs["Color"])
        nt.links.new(oscurecer.outputs[0], bsdf.inputs["Base Color"])
        nt.links.new(img("Rough", 0, False).outputs["Color"], bsdf.inputs["Roughness"])
        nm = node(nt, "ShaderNodeNormalMap", (-300, -300))
        nt.links.new(img("nor_gl", -300, False).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1)
    return m

def suelo():
    bpy.ops.mesh.primitive_plane_add(size=20)
    p = bpy.context.object
    p.name = "K_Suelo"
    p.data.materials.append(mat_suelo())

# ---------------------------------------------------------------- material del traje + Rayos-K
def grupo_rayos_k():
    g = bpy.data.node_groups.get("K_RayosK")
    if g:
        return g
    g = bpy.data.node_groups.new("K_RayosK", "ShaderNodeTree")
    g.interface.new_socket("Rayos-K", in_out="OUTPUT", socket_type="NodeSocketFloat")
    v = g.nodes.new("ShaderNodeValue")
    v.name = v.label = "Rayos-K"
    v.outputs[0].default_value = 0.0
    o = g.nodes.new("NodeGroupOutput")
    o.location = (300, 0)
    g.links.new(v.outputs[0], o.inputs[0])
    return g

def mat_traje(nombre, activable=True):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    try:
        m.surface_render_method = "BLENDED"
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    traje = node(nt, "ShaderNodeBsdfPrincipled", (0, 300), **{
        "Base Color": (0.012, 0.012, 0.014, 1), "Roughness": 0.38, "Coat Weight": 0.5})
    # Holograma: bordes verdes (fresnel) + interior transparente
    lw = node(nt, "ShaderNodeLayerWeight", (-300, -100), Blend=0.25)
    holo_em = node(nt, "ShaderNodeEmission", (0, -150), Color=VERDE, Strength=4.0)
    transp = node(nt, "ShaderNodeBsdfTransparent", (0, -50))
    holo = node(nt, "ShaderNodeMixShader", (250, -100))
    nt.links.new(lw.outputs["Facing"], holo.inputs[0])
    nt.links.new(transp.outputs[0], holo.inputs[1])
    nt.links.new(holo_em.outputs[0], holo.inputs[2])
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = grupo_rayos_k()
    grp.location = (250, 150)
    modo = node(nt, "ShaderNodeMixShader", (500, 100))
    nt.links.new(grp.outputs[0], modo.inputs[0])
    nt.links.new(traje.outputs[0], modo.inputs[1])
    nt.links.new(holo.outputs[0], modo.inputs[2])
    final = modo
    if activable:
        act = nt.nodes.new("ShaderNodeValue")
        act.name = act.label = "Activacion"
        act.location = (250, -350)
        mult = node(nt, "ShaderNodeMath", (450, -350))
        mult.operation = "MULTIPLY"
        mult.inputs[1].default_value = 12.0
        nt.links.new(act.outputs[0], mult.inputs[0])
        glow = node(nt, "ShaderNodeEmission", (650, -250), Color=VERDE)
        nt.links.new(mult.outputs[0], glow.inputs["Strength"])
        final = node(nt, "ShaderNodeAddShader", (750, 0))
        nt.links.new(modo.outputs[0], final.inputs[0])
        nt.links.new(glow.outputs[0], final.inputs[1])
    nt.links.new(final.outputs[0], out.inputs["Surface"])
    return m

def mat_emision(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em = node(nt, "ShaderNodeEmission", (0, 0), Color=color, Strength=fuerza)
    out = node(nt, "ShaderNodeOutputMaterial", (250, 0))
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m

# ---------------------------------------------------------------- personaje
# (nombre, posición, escala, zona muscular o None)
PIEZAS = [
    ("cabeza", (0, 0, 1.72), (0.105, 0.115, 0.135), None),
    ("cuello", (0, 0, 1.58), (0.06, 0.06, 0.06), None),
    ("pecho", (0, 0, 1.38), (0.21, 0.12, 0.15), "pectorales"),
    ("abdomen", (0, 0, 1.13), (0.15, 0.1, 0.14), "abdominales"),
    ("pelvis", (0, 0, 0.94), (0.16, 0.11, 0.1), "gluteos"),
]
for s, lado in ((1, "R"), (-1, "L")):
    PIEZAS += [
        (f"deltoides.{lado}", (s * 0.25, 0, 1.46), (0.085, 0.085, 0.08), "hombros"),
        (f"biceps.{lado}", (s * 0.29, 0, 1.25), (0.058, 0.062, 0.13), "biceps"),
        (f"antebrazo.{lado}", (s * 0.31, 0, 1.0), (0.047, 0.05, 0.13), None),
        (f"puno.{lado}", (s * 0.315, 0, 0.84), (0.048, 0.05, 0.05), None),
        (f"cuadriceps.{lado}", (s * 0.1, 0, 0.67), (0.088, 0.092, 0.21), "cuadriceps"),
        (f"gemelo.{lado}", (s * 0.1, 0, 0.3), (0.062, 0.066, 0.16), "gemelos"),
        (f"pie.{lado}", (s * 0.1, -0.04, 0.04), (0.05, 0.1, 0.035), None),
    ]

def buscar_personaje_propio():
    if not bpy.data.filepath:
        return None
    for ext in (".glb", ".gltf", ".fbx"):
        p = bpy.path.abspath("//personaje_k" + ext)
        if os.path.exists(p):
            return p
    return None

def personaje():
    raiz = bpy.data.objects.new("K_Personaje", None)
    bpy.context.collection.objects.link(raiz)
    musculos = {}

    propio = buscar_personaje_propio()
    if propio:
        if propio.endswith(".fbx"):
            bpy.ops.import_scene.fbx(filepath=propio)
        else:
            bpy.ops.import_scene.gltf(filepath=propio)
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.parent = raiz
        print("[K] Personaje propio importado:", propio)
    else:
        traje = mat_traje("K_Traje", activable=False)
        for nombre, loc, esc, zona in PIEZAS:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=loc)
            o = bpy.context.object
            o.name = "K_" + nombre
            o.scale = esc
            bpy.ops.object.shade_smooth()
            if zona:
                musculos.setdefault(zona, mat_traje("K_Musculo_" + zona))
                o.data.materials.append(musculos[zona])
            else:
                o.data.materials.append(traje)
            o.parent = raiz
        # Ojos blancos
        ojo = mat_emision("K_Ojos", (1, 1, 1, 1), 6.0)
        for s in (1, -1):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(s * 0.045, -0.1, 1.745))
            o = bpy.context.object
            o.name = "K_ojo"
            o.scale = (0.03, 0.012, 0.016)
            o.rotation_euler = (0, s * 0.35, 0)
            o.data.materials.append(ojo)
            o.parent = raiz

    # Emblema K (en ambos casos; muévelo al pecho si usas tu modelo)
    curva = bpy.data.curves.new("K_Emblema", "FONT")
    curva.body = "K"
    curva.size = 0.17
    curva.extrude = 0.008
    curva.align_x, curva.align_y = "CENTER", "CENTER"
    k = bpy.data.objects.new("K_Emblema", curva)
    bpy.context.collection.objects.link(k)
    k.location = (0, -0.128, 1.39)
    k.rotation_euler = (math.radians(90), 0, 0)
    km = mat_emision("K_Emblema", VERDE, 8.0)
    k.data.materials.append(km)
    k.parent = raiz
    # Anillo de energía alrededor de la K
    bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.004, location=(0, -0.13, 1.39),
                                     rotation=(math.radians(75), math.radians(20), 0))
    anillo = bpy.context.object
    anillo.name = "K_Anillo"
    anillo.data.materials.append(km)
    anillo.parent = raiz
    luz_k = bpy.data.lights.new("K_LuzPecho", "POINT")
    luz_k.color, luz_k.energy = VERDE[:3], 15
    lk = bpy.data.objects.new("K_LuzPecho", luz_k)
    bpy.context.collection.objects.link(lk)
    lk.location = (0, -0.25, 1.39)
    lk.parent = raiz
    return musculos, km, anillo

# ---------------------------------------------------------------- equipo de gimnasio
def buscar_modelo_polyhaven():
    lista = ph_json("/assets?t=models")
    for kw in MODELOS_KEYWORDS:
        for aid, info in lista.items():
            texto = " ".join([aid, info.get("name", "")] + info.get("tags", []) + info.get("categories", [])).lower()
            if kw in texto:
                g = ph_json(f"/files/{aid}")["gltf"][RES]["gltf"]
                carpeta = os.path.join(cache_dir(), "models", aid)
                ruta = download(g["url"], os.path.join(carpeta, os.path.basename(g["url"])))
                for rel, f in g.get("include", {}).items():
                    download(f["url"], os.path.join(carpeta, rel))
                return ruta
    raise LookupError("sin modelos de gimnasio")

def mancuerna(x, nombre):
    metal = bpy.data.materials.get("K_Metal") or bpy.data.materials.new("K_Metal")
    metal.use_nodes = True
    b = metal.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.03, 0.03, 0.03, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.3
    partes = []
    for dx, r, d in ((0, 0.018, 0.32), (-0.13, 0.075, 0.06), (0.13, 0.075, 0.06)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=d, location=(x + dx, -0.4, 0.075),
                                            rotation=(0, math.radians(90), 0))
        partes.append(bpy.context.object)
    for p in partes:
        p.data.materials.append(metal)
        p.select_set(True)
    bpy.context.view_layer.objects.active = partes[0]
    bpy.ops.object.join()
    bpy.context.object.name = nombre
    bpy.ops.object.shade_smooth()

def equipo():
    ruta = first_ok(["modelos"], lambda _: buscar_modelo_polyhaven())
    if ruta:
        bpy.ops.import_scene.gltf(filepath=ruta)
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.location = (0.7, -0.3, 0)
    else:
        mancuerna(0.65, "K_Mancuerna.R")
        mancuerna(-0.65, "K_Mancuerna.L")

# ---------------------------------------------------------------- panel holográfico de datos
def panel_dato():
    bpy.ops.mesh.primitive_plane_add(size=1, location=(1.05, 0.1, 1.35), rotation=(math.radians(90), 0, math.radians(-15)))
    p = bpy.context.object
    p.name = "K_PanelDato"
    p.scale = (0.75, 0.45, 1)
    bpy.ops.object.modifier_add(type="WIREFRAME")
    p.modifiers[-1].thickness = 0.008
    p.data.materials.append(mat_emision("K_Holo", VERDE, 3.0))
    curva = bpy.data.curves.new("K_TextoDato", "FONT")
    curva.body = "DATO CIENTÍFICO\n(edítame)"
    curva.size = 0.07
    curva.align_x = "CENTER"
    t = bpy.data.objects.new("K_TextoDato", curva)
    bpy.context.collection.objects.link(t)
    t.location = (1.05, 0.09, 1.4)
    t.rotation_euler = p.rotation_euler
    t.data.materials.append(bpy.data.materials["K_Holo"])
    return p, t

# ---------------------------------------------------------------- luces y cámara
def area(nombre, loc, energia, color=(1, 1, 1), size=1.5, mirar=(0, 0, 1.2)):
    l = bpy.data.lights.new(nombre, "AREA")
    l.energy, l.color, l.size = energia, color, size
    o = bpy.data.objects.new(nombre, l)
    bpy.context.collection.objects.link(o)
    o.location = loc
    tc = o.constraints.new("TRACK_TO")
    tc.target = objetivo(mirar)
    return o

_objetivos = {}
def objetivo(loc):
    if loc not in _objetivos:
        e = bpy.data.objects.new("K_Objetivo", None)
        bpy.context.collection.objects.link(e)
        e.location = loc
        _objetivos[loc] = e
    return _objetivos[loc]

def luces_camara():
    area("K_Key", (-2.2, -2.5, 2.6), 350, size=1.2)
    area("K_Fill", (2.5, -2.0, 1.4), 60, (0.7, 0.85, 1.0), size=2)
    area("K_RimVerde.L", (-1.6, 1.8, 2.2), 900, VERDE[:3], size=0.6)
    area("K_RimVerde.R", (1.6, 1.8, 2.2), 900, VERDE[:3], size=0.6)
    s = bpy.data.lights.new("K_Cenital", "SPOT")
    s.energy, s.spot_size, s.spot_blend = 1500, math.radians(35), 0.4
    so = bpy.data.objects.new("K_Cenital", s)
    bpy.context.collection.objects.link(so)
    so.location = (0, 0, 4.5)

    cam = bpy.data.cameras.new("K_Camara")
    cam.lens = 35
    cam.dof.use_dof = True
    cam.dof.aperture_fstop = 2.8
    cam.dof.focus_object = objetivo((0, 0, 1.2))
    c = bpy.data.objects.new("K_Camara", cam)
    bpy.context.collection.objects.link(c)
    c.constraints.new("TRACK_TO").target = objetivo((0, 0, 1.2))
    bpy.context.scene.camera = c
    # Push-in lento: el plano "épico" de entrada
    c.location = (0.4, -6.0, 0.9)
    c.keyframe_insert("location", frame=1)
    c.location = (0.15, -3.4, 1.3)
    c.keyframe_insert("location", frame=300)

# ---------------------------------------------------------------- bloom (compositor)
def bloom():
    sc = bpy.context.scene
    try:
        if hasattr(sc, "compositing_node_group"):  # Blender 5.x
            nt = bpy.data.node_groups.new("K_Compositor", "CompositorNodeTree")
            sc.compositing_node_group = nt
            ri = nt.nodes.new("CompositorNodeRLayers")
            gl = nt.nodes.new("CompositorNodeGlare")
            nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            out = nt.nodes.new("NodeGroupOutput")
            for nombre, val in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 0.8), ("Size", 0.6)):
                if nombre in gl.inputs:
                    gl.inputs[nombre].default_value = val
            nt.links.new(ri.outputs["Image"], gl.inputs["Image"])
            nt.links.new(gl.outputs["Image"], out.inputs[0])
        else:  # Blender 4.2 - 4.5
            sc.use_nodes = True
            nt = sc.node_tree
            ri, comp = nt.nodes["Render Layers"], nt.nodes["Composite"]
            gl = nt.nodes.new("CompositorNodeGlare")
            gl.glare_type, gl.quality, gl.threshold, gl.size = "BLOOM", "HIGH", 0.8, 7
            nt.links.new(ri.outputs["Image"], gl.inputs["Image"])
            nt.links.new(gl.outputs["Image"], comp.inputs["Image"])
    except Exception as e:
        print("[K] Bloom no configurado (hazlo a mano en Compositor > Glare > Bloom):", e)

# ---------------------------------------------------------------- animación de ejemplo
def animar(musculos, km, anillo):
    em = km.node_tree.nodes["Emission"].inputs["Strength"]
    for f in range(1, 301, 15):  # latido de la K
        key(em, f, 10.0)
        key(em, f + 7, 4.0)
    anillo.rotation_mode = "XYZ"
    anillo.keyframe_insert("rotation_euler", frame=1)
    anillo.rotation_euler[2] += math.radians(720)
    anillo.keyframe_insert("rotation_euler", frame=300)

    rk = grupo_rayos_k().nodes["Rayos-K"].outputs[0]
    key(rk, 1, 0.0)
    key(rk, 90, 0.0)
    key(rk, 120, 1.0)  # ¡activa la visión Rayos-K!
    # Sentadilla: cuádriceps -> glúteos -> abdominales (core)
    tramos = {"cuadriceps": (125, 165), "gluteos": (165, 205), "abdominales": (205, 245)}
    for zona, mat in musculos.items():
        act = mat.node_tree.nodes["Activacion"].outputs[0]
        key(act, 1, 0.0)
        if zona in tramos:
            ini, fin = tramos[zona]
            key(act, ini, 0.0)
            key(act, ini + 12, 1.0)
            key(act, fin + 40, 1.0)  # se quedan encendidos: se ve el "mapa" completo
            key(act, 290, 0.0)

# ---------------------------------------------------------------- main
def main():
    limpiar()
    mundo()
    suelo()
    musculos, km, anillo = personaje()
    equipo()
    panel_dato()
    luces_camara()
    bloom()
    animar(musculos, km, anillo)
    bpy.context.scene.frame_set(200)
    if "--" in sys.argv:
        destino = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
        bpy.ops.wm.save_as_mainfile(filepath=destino)
        print("[K] Guardado en", destino)
    print("[K] Escena lista. Dale a Play (barra espaciadora) para ver la animación.")

main()
