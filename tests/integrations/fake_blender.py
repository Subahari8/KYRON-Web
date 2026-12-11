"""A small fake of ``bpy`` and ``bmesh`` for the KYRON Bridge add-on tests.

It models only what the add-on uses: data-blocks with session identities and
unique names, the scene collection, material slots, a 4x4 world matrix from
the location, ``bpy.ops.ed.undo_push`` and the ``bmesh`` primitive operators.
Failures can be injected by call name.
"""

from __future__ import annotations

import itertools
from types import SimpleNamespace

_UIDS = itertools.count(1000)


class Failures:
    def __init__(self) -> None:
        self.fail: dict[str, int] = {}  # call name -> fail on the n-th call (1-based)
        self.counts: dict[str, int] = {}

    def check(self, name: str) -> None:
        self.counts[name] = self.counts.get(name, 0) + 1
        if self.fail.get(name) == self.counts[name]:
            raise RuntimeError(f"injected failure in {name}")


class ID:
    def __init__(self, name: str) -> None:
        self.name = name
        self.session_uid = next(_UIDS)


class Material(ID):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.diffuse_color = (0.8, 0.8, 0.8, 1.0)
        self.metallic = 0.0
        self.roughness = 0.5
        self.node_tree = None


class Mesh(ID):
    def __init__(self, name: str, failures: Failures) -> None:
        super().__init__(name)
        self.materials = _MaterialList(failures)
        self.built = False


class _MaterialList(list):
    def __init__(self, failures: Failures) -> None:
        super().__init__()
        self._failures = failures

    def append(self, material) -> None:  # type: ignore[override]
        self._failures.check("mesh.materials.append")
        super().append(material)


class Object(ID):
    def __init__(self, name: str, data) -> None:
        super().__init__(name)
        self.data = data
        self.location = (0.0, 0.0, 0.0)
        self.users_collection: list = []

    @property
    def matrix_world(self):
        x, y, z = self.location
        return [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]

    @property
    def material_slots(self):
        mats = self.data.materials if self.data is not None else []
        return [SimpleNamespace(material=m) for m in mats]

    @property
    def active_material(self):
        slots = self.material_slots
        return slots[0].material if slots else None


class Collection(list):
    """A bpy.data collection: iterable, ``get(name)``, ``new(...)`` with unique names."""

    def __init__(self, factory, failures: Failures, label: str) -> None:
        super().__init__()
        self._factory, self._failures, self._label = factory, failures, label

    def get(self, name: str):
        return next((item for item in self if item.name == name), None)

    def _unique(self, name: str) -> str:
        if self.get(name) is None:
            return name
        for n in itertools.count(1):
            candidate = f"{name}.{n:03d}"
            if self.get(candidate) is None:
                return candidate
        raise AssertionError

    def new(self, name: str, *args):
        self._failures.check(f"{self._label}.new")
        item = self._factory(self._unique(name), *args)
        self.append(item)
        return item


class SceneObjects:
    def __init__(self, failures: Failures, master) -> None:
        self._failures, self._master = failures, master

    def link(self, obj) -> None:
        self._failures.check("collection.objects.link")
        obj.users_collection.append(self._master)


class FakeBpy:
    def __init__(self) -> None:
        self.failures = Failures()
        self.undo_pushes: list[str] = []
        self.undo_fails = False
        self.snapshot_fails_after = None  # fail the n-th iteration over data.objects
        meshes = Collection(lambda name: Mesh(name, self.failures), self.failures, "meshes")
        master = SimpleNamespace(name="Scene Collection")
        self._objects = Collection(Object, self.failures, "objects")
        self.data = SimpleNamespace(objects=self._objects, meshes=meshes,
                                    materials=Collection(Material, self.failures, "materials"))
        scene = SimpleNamespace(collection=SimpleNamespace(objects=SceneObjects(self.failures, master)))
        self.context = SimpleNamespace(scene=scene, window_manager=None)

        def undo_push(message: str) -> None:
            if self.undo_fails:
                raise RuntimeError("undo push failed")
            self.undo_pushes.append(message)

        self.ops = SimpleNamespace(ed=SimpleNamespace(undo_push=undo_push))

    def add_user_object(self, name: str = "UserCube"):
        mesh = self.data.meshes.new(name)
        obj = self.data.objects.new(name, mesh)
        self.context.scene.collection.objects.link(obj)
        self.failures.counts.clear()
        return obj


class FakeBmesh:
    def __init__(self, failures: Failures) -> None:
        failures_ref = failures

        class BM:
            def to_mesh(self, mesh) -> None:
                failures_ref.check("bm.to_mesh")
                mesh.built = True

            def free(self) -> None:
                pass

        def op(name):
            def run(bm, **kwargs) -> None:
                failures_ref.check(f"bmesh.ops.{name}")
            return run

        self.new = BM
        self.ops = SimpleNamespace(**{n: op(n) for n in ("create_cube", "create_uvsphere", "create_cone", "create_grid")})
