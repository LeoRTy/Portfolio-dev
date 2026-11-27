"""
Gera projetos 3MF no formato Bambu/Orca (lido pelo Anycubic Slicer Next, OrcaSlicer e Bambu Studio)
com os FILAMENTOS JA CONFIGURADOS e as pecas ja pintadas com a cor certa.

  saida/PROJETO_pecas_coloridas.3mf  -> 1 mesa por cor, pecas deitadas p/ imprimir, filamento ja atribuido
                                        (a mesa da placa troca sozinha p/ preto na altura do texto)
  saida/PROJETO_boneco_montado.3mf   -> boneco montado e colorido, so para visualizar

Impressora: Anycubic Kobra S1, bico 0.4, PLA Anycubic, processo 0.20mm Standard
(perfis em perfis_kobra_s1/, tirados do OrcaSlicer).
"""
import os, json, math, uuid, zipfile
import numpy as np
from gerar_boneco import build, print_pose, pack, mesh_arrays, COLORS, OUT

HERE = os.path.dirname(os.path.abspath(__file__))
PROF = os.path.join(HERE, "perfis_kobra_s1")
BED = 250.0
GAP = 1.0 / 5.0                    # LOGICAL_PART_PLATE_GAP do Bambu/Orca
APP = "BambuStudio-01.09.00.00"   # cabecalho reconhecido por Bambu, Orca e Anycubic Slicer Next

# ordem dos filamentos (slot 1..10)
FIL = ["verde", "branco", "preto", "jeans", "madeira", "verde_escuro", "dourado", "transparente", "vermelho", "rosa"]
FIL_NAME = {
    "verde": "Verde claro", "branco": "Branco", "preto": "Preto", "jeans": "Azul claro",
    "madeira": "Marrom", "verde_escuro": "Verde escuro", "dourado": "Dourado",
    "transparente": "Transparente", "vermelho": "Vinho", "rosa": "Rosa",
}
META = {"type", "name", "from", "instantiation", "inherits", "setting_id", "filament_id",
        "default_filament_colour", "version", "is_custom_defined", "description"}

def ext(ck):
    return FIL.index(ck) + 1

def project_settings():
    m = json.load(open(os.path.join(PROF, "machine.json")))
    p = json.load(open(os.path.join(PROF, "process.json")))
    f = json.load(open(os.path.join(PROF, "filament.json")))
    n = len(FIL)
    cfg = {}
    for src in (m, p):
        for k, v in src.items():
            if k not in META:
                cfg[k] = v
    for k, v in f.items():
        if k in META or k == "bed_type":
            continue
        cfg[k] = [v[0]] * n if isinstance(v, list) and len(v) >= 1 else v
    cfg["filament_colour"] = [COLORS[c][0] for c in FIL]
    cfg["filament_settings_id"] = [f["name"]] * n
    cfg["filament_ids"] = [f.get("filament_id", "")] * n
    cfg["print_settings_id"] = p["name"]
    cfg["printer_settings_id"] = m["name"]
    cfg["inherits_group"] = [""] * (n + 2)
    cfg["different_settings_to_system"] = [""] * (n + 2)
    cfg["flush_volumes_matrix"] = [("0" if i == j else "280") for i in range(n) for j in range(n)]
    cfg["flush_volumes_vector"] = ["140"] * (2 * n)
    cfg["name"] = "project_settings"
    cfg["from"] = "project"
    cfg["version"] = "1.9.0.0"
    return cfg

def plate_origin(i, count):
    v = math.sqrt(count); r = round(v)
    cols = r + 1 if v > r else r
    row, col = divmod(i, cols)
    return np.array([col * BED * (1 + GAP), -row * BED * (1 + GAP), 0.0])

def _u():
    return str(uuid.uuid4())

def write_bambu_3mf(path, objects, plates, custom_gcode=None, thumbs=None):
    """
    objects: lista de dicts {name, parts:[(nome_parte, manifold, extrusora)], pos:(x,y,z)}
             (as malhas das partes ja estao nas coordenadas do objeto)
    plates:  lista de (nome_mesa, [indices de objects])
    custom_gcode: {indice_mesa: [(altura_z, extrusora)]}  troca de filamento por altura
    """
    sub = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
           'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
           'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">',
           f'<metadata name="BambuStudio:3mfVersion">1</metadata>', '<resources>']
    main = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">',
            f'<metadata name="Application">{APP}</metadata>',
            '<metadata name="BambuStudio:3mfVersion">1</metadata>',
            '<metadata name="Title">Boneco Contratadas</metadata>',
            '<resources>']
    cfg = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>']
    build_items = []
    next_id = 1
    obj_ids = []
    ident = 100
    for o in objects:
        part_ids = []
        for pname, m, e in o["parts"]:
            v, t = mesh_arrays(m)
            pid = next_id; next_id += 1
            sub.append(f'<object id="{pid}" p:UUID="{_u()}" type="model"><mesh><vertices>')
            sub.append("".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in v))
            sub.append('</vertices><triangles>')
            sub.append("".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t))
            sub.append('</triangles></mesh></object>')
            part_ids.append((pid, pname, e, len(t)))
        oid = next_id; next_id += 1
        obj_ids.append(oid)
        main.append(f'<object id="{oid}" p:UUID="{_u()}" type="model"><components>')
        for pid, _, _, _ in part_ids:
            main.append(f'<component p:path="/3D/Objects/object_1.model" objectid="{pid}" p:UUID="{_u()}" '
                        f'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
        main.append('</components></object>')
        x, y, z = o["pos"]
        build_items.append(f'<item objectid="{oid}" p:UUID="{_u()}" transform="1 0 0 0 1 0 0 0 1 {x:.4f} {y:.4f} {z:.4f}" printable="1"/>')
        cfg.append(f'<object id="{oid}">')
        cfg.append(f'<metadata key="name" value="{o["name"]}"/>')
        cfg.append(f'<metadata key="extruder" value="{part_ids[0][2]}"/>')
        for pid, pname, e, nt in part_ids:
            cfg.append(f'<part id="{pid}" subtype="normal_part">')
            cfg.append(f'<metadata key="name" value="{pname}"/>')
            cfg.append('<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>')
            cfg.append(f'<metadata key="extruder" value="{e}"/>')
            cfg.append(f'<mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0" face_count="{nt}"/>')
            cfg.append('</part>')
        cfg.append('</object>')
    for pi, (pname, idxs) in enumerate(plates):
        cfg.append('<plate>')
        cfg.append(f'<metadata key="plater_id" value="{pi + 1}"/>')
        cfg.append(f'<metadata key="plater_name" value="{pname}"/>')
        cfg.append('<metadata key="locked" value="false"/>')
        for k in idxs:
            ident += 1
            cfg.append('<model_instance>')
            cfg.append(f'<metadata key="object_id" value="{obj_ids[k]}"/>')
            cfg.append('<metadata key="instance_id" value="0"/>')
            cfg.append(f'<metadata key="identify_id" value="{ident}"/>')
            cfg.append('</model_instance>')
        cfg.append('</plate>')
    cfg.append('</config>')
    sub.append('</resources><build/></model>')
    main.append('</resources>')
    main.append(f'<build p:UUID="{_u()}">')
    main.extend(build_items)
    main.append('</build></model>')

    gc = None
    if custom_gcode:
        gc = ['<?xml version="1.0" encoding="utf-8"?>', '<custom_gcodes_per_layer>']
        for pi, items in custom_gcode.items():
            gc.append('<plate>')
            gc.append(f'<plate_info id="{pi + 1}"/>')
            for zt, e in items:
                gc.append(f'<layer top_z="{zt:.4f}" type="2" extruder="{e}" color="{COLORS[FIL[e - 1]][0]}" extra="" gcode="tool_change"/>')
            gc.append('<mode value="MultiAsSingle"/>')
            gc.append('</plate>')
        gc.append('</custom_gcodes_per_layer>')

    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Default Extension="config" ContentType="text/xml"/>'
          '<Default Extension="xml" ContentType="text/xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            + ('<Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>' if thumbs else '')
            + '</Relationships>')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
             '</Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", "\n".join(main))
        z.writestr("3D/_rels/3dmodel.model.rels", mrels)
        z.writestr("3D/Objects/object_1.model", "\n".join(sub))
        z.writestr("Metadata/model_settings.config", "\n".join(cfg))
        z.writestr("Metadata/project_settings.config", json.dumps(project_settings(), indent=4, ensure_ascii=False))
        if gc:
            z.writestr("Metadata/custom_gcode_per_layer.xml", "\n".join(gc))
        for i, png in enumerate(thumbs or []):
            z.write(png, f"Metadata/plate_{i + 1}.png")

def local(m):
    """leva a malha para coordenadas do objeto: centro XY na origem, base em z=0"""
    b = m.bounding_box()
    c = np.array([(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]])
    return m.translate(tuple(-c)), c

if __name__ == "__main__":
    P, color, ARM, J = build()

    # ---------- 1) projeto de impressao: uma mesa por cor
    posed = {n: print_pose(n, P[n], ARM) for n in P if n not in ("placa", "placa_texto")}
    plate_parts = print_pose("placa", P["placa"] + P["placa_texto"].translate((0, 0.05, 0)), ARM)
    plate_only = print_pose("placa", P["placa"], ARM)
    placa_h = plate_only.bounding_box()[5]          # topo da placa (1.6 mm) -> comeca o texto
    groups = {}
    for n in posed:
        groups.setdefault(color[n], []).append(n)
    order = ["madeira", "verde", "branco", "preto", "jeans", "verde_escuro", "dourado", "transparente", "vermelho", "rosa"]
    objects, plates, custom = [], [], {}
    plate_list = [(ck, groups.get(ck, [])) for ck in order if groups.get(ck) or ck == "dourado"]
    total = len(plate_list)
    for pi, (ck, ns) in enumerate(plate_list):
        org = plate_origin(pi, total)
        idxs = []
        if ck == "dourado":
            items = [("placa", plate_parts)]
        else:
            items = [(n, posed[n]) for n in ns]
        bb = 230.0
        packed = pack(items, bed=bb)
        # centraliza o conjunto na mesa
        mins = np.min([m.bounding_box()[:2] for _, m in packed], axis=0)
        maxs = np.max([m.bounding_box()[3:5] for _, m in packed], axis=0)
        shift = np.array([BED / 2, BED / 2]) - (mins + maxs) / 2
        for n, m in packed:
            m = m.translate((shift[0], shift[1], 0))
            lm, c = local(m)
            objects.append(dict(name=n, parts=[(n, lm, ext(color[n] if n != "placa" else "dourado"))], pos=tuple(c + org)))
            idxs.append(len(objects) - 1)
        nome = FIL_NAME[ck]
        if ck == "dourado":
            nome = "Dourado + texto preto"
            custom[pi] = [(placa_h + 0.2, ext("preto"))]
        plates.append((nome, idxs))
    write_bambu_3mf(os.path.join(OUT, "PROJETO_pecas_coloridas.3mf"), objects, plates, custom)

    # ---------- 2) boneco montado colorido (um objeto, cada peca uma parte com seu filamento)
    names = list(P.keys())
    allm = P[names[0]]
    for n in names[1:]:
        allm = allm + P[n]
    b = allm.bounding_box()
    c = np.array([(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2]])
    parts = [(n, P[n].translate(tuple(-c)), ext(color[n])) for n in names]
    obj = dict(name="Boneco Contratadas (montado)", parts=parts, pos=(BED / 2, BED / 2, 0.0))
    write_bambu_3mf(os.path.join(OUT, "PROJETO_boneco_montado.3mf"), [obj], [("Boneco montado", [0])])
    print("mesas:", [p[0] for p in plates])
    print("ok")
