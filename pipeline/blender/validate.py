"""Reopen an authoring scene and check its required structure and geographic fields."""
import json
import sys

import bpy
import numpy as np


def topology(obj):
    data = obj.data
    loops = np.empty(len(data.loops), dtype=np.int32)
    data.loops.foreach_get("edge_index", loops)
    touches = np.bincount(loops, minlength=len(data.edges))
    coordinates = np.empty((len(data.vertices), 3), dtype=np.float32)
    data.vertices.foreach_get("co", coordinates.ravel())
    assert np.isfinite(coordinates).all(), obj.name
    data.calc_loop_triangles()
    return {
        "vertices": len(data.vertices),
        "faces": len(data.polygons),
        "triangles": len(data.loop_triangles),
        "boundaryEdges": int(np.count_nonzero(touches == 1)),
        "unattachedEdges": int(np.count_nonzero(touches == 0)),
        "nonManifoldEdges": int(np.count_nonzero(touches > 2)),
    }


def validate(kind):
    scene = bpy.context.scene
    assert scene.camera and scene.render.engine == "CYCLES"
    assert bpy.data.texts.get("DATA_AND_ATTRIBUTION")
    assert all(not file.library for file in bpy.data.objects)
    assert all(image.packed_file for image in bpy.data.images if image.source == "FILE")
    if kind in {"europe","mont-blanc"}:
        globe=kind=="europe"
        surface=next(ob for ob in scene.objects if ob.type=="MESH" and
                     ("elevation_meters" if globe else "source_elevation_m") in ob.data.attributes)
        geometry=topology(surface)
        assert geometry["vertices"]>700000 and geometry["nonManifoldEdges"]==geometry["unattachedEdges"]==0
        assert (geometry["boundaryEdges"]==0) == globe
        attribute=surface.data.attributes["elevation_meters" if globe else "source_elevation_m"]
        heights=np.empty(len(attribute.data),np.float32)
        attribute.data.foreach_get('value',heights)
        assert np.isfinite(heights).all()
        trees=next(o for o in scene.objects if "tree_count" in o)
        assert trees["tree_count"]==len(trees.data.vertices)>5000 and trees.modifiers[0].node_group
        assert len(scene.objects['SM_Cloud sea • procedural volumetric banks'].data.materials)==1
        if globe:
            assert heights.min() < -5000 and heights.max() > 4500
            sites=[o for o in scene.objects if "longitude_deg" in o]
            assert len(sites)==2 and np.allclose(sorted(o["longitude_deg"] for o in sites),[2.2945,12.4923])
            assert all(len(o.data.polygons)>900 for o in sites)
        else:
            assert 4700<heights.max()<4900
            sites=[o for o in scene.objects if o.name.startswith(('SM_Lift','SM_Aiguille'))]
            assert len(sites)==3
            car=next(o for o in sites if o.animation_data)
            points=[]
            for f in (1,56,112):
                scene.frame_set(f); points.append(np.array(car.location))
            assert np.allclose(points[0],points[2]) and np.linalg.norm(points[0]-points[1])>.2
        print("MODEL_VALID",json.dumps({"scene":kind,"surface":geometry,"sourceMetresRange":
              [float(heights.min()),float(heights.max())],"trees":trees["tree_count"],
              "landmarks":[s.name for s in sites],"camera":scene.camera.name,
              "packedTextures":[im.name for im in bpy.data.images if im.packed_file]}))
        return
    trees = bpy.data.collections["COL_Forest"]
    assert len(trees.objects) > 1000
    scan_meshes={obj.data for obj in trees.objects if obj.data.get("source_asset")}
    assert {m.get("source_asset") for m in scan_meshes}==({"fir_tree_01"} if kind=="alps" else {"tree_small_02"})
    assert all(len(m.polygons)>200_000 for m in scan_meshes)
    assert [scene.frame_start,scene.frame_end,scene.render.fps]==[1,96,24]
    weather=bpy.data.collections["COL_Clouds" if kind=="earth" else "COL_Valley mist"].objects
    assert len(weather)==(11 if kind=="earth" else 3)
    for obj in weather:
        assert any(n.type=="VOLUME_CUBE" for n in obj.modifiers[0].node_group.nodes)
    phase_mat=bpy.data.materials["MAT_Cast blue ocean" if kind=="earth" else "MAT_Glacial stream"]
    phase=next(n for n in phase_mat.node_tree.nodes if n.label=="4 s · loop phase in radians").outputs[0]
    points=[]
    phases=[]
    for frame in (1,25,97):
        scene.frame_set(frame)
        dg=bpy.context.evaluated_depsgraph_get()
        points.append(np.array([o.evaluated_get(dg).matrix_world.translation[:] for o in weather]))
        phases.append(float(phase.default_value))
    assert np.allclose(points[0],points[2],atol=1e-5) and np.linalg.norm(points[1]-points[0])>.05
    assert np.allclose(phases,[0,np.pi/2,0],atol=1e-5),phases
    scene.frame_set(1)
    names = (["ETOPO Earth relief", "Ocean shell"] if kind == "earth"
             else ["Alpine geological cutaway", "Cast lake and exposed water section"])
    for name in names:
        obj = bpy.data.objects[f"SM_{name}"]
        stats = topology(obj)
        assert stats["boundaryEdges"] == stats["nonManifoldEdges"] == stats["unattachedEdges"] == 0, stats
        print("MODEL_TOPOLOGY", name, json.dumps(stats))
    elevation = bpy.data.objects[f"SM_{names[0]}"].data.attributes[
        "elevation_meters" if kind == "earth" else "source_elevation_m"]
    readings = np.empty(len(elevation.data), dtype="f4")
    elevation.data.foreach_get("value", readings)
    assert float(readings.max()) > (4300 if kind == "alps" else 4900)
    if kind == "alps":
        for name in ("Crevassed glacial tongue", "Glacial stream terrain ribbon", "Hut slate roof"):
            assert bpy.data.objects.get(f"SM_{name}")
    else:
        assert len(bpy.data.collections["COL_Clouds"].objects) == 11
    print("MODEL_VALID", json.dumps({"scene": kind, "objects": len(scene.objects), "trees": len(trees.objects),
          "camera": scene.camera.name, "measuredMax": float(readings.max()),
          "scanInstances":sum(o.data in scan_meshes for o in trees.objects),
          "scanPrototypes":{m.name:len(m.polygons) for m in scan_meshes},
          "packedImages":sum(bool(im.packed_file) for im in bpy.data.images),
          "weatherGroups":len(weather),"phaseRadians":phases}))


validate(sys.argv[-1])
