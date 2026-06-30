# Product Requirements Document (PRD)

# Universal 3D Feature Extraction & YAML Representation Engine

## 1. Vision

Develop a universal feature extraction engine capable of parsing any 3D CAD model and generating a comprehensive, deterministic YAML representation of its geometry, topology, manufacturing features, and spatial relationships.

The system should understand a CAD model similarly to how an LLM understands text—identifying every meaningful entity, its properties, and its relationships to other entities.

The output serves as a canonical representation for AI reasoning, search, manufacturing, reverse engineering, and digital twin applications.

---

# 2. Objectives

The engine shall:

* Parse arbitrary CAD models.
* Identify every geometric entity.
* Identify every topological entity.
* Extract measurable properties.
* Determine spatial relationships.
* Produce a hierarchical YAML representation.
* Remain independent of any specific CAD software.

---

# 3. Supported Input Formats

### Phase 1

* STEP (.step/.stp)

### Phase 2

* IGES
* Parasolid
* SolidWorks
* Fusion 360 Export

### Phase 3

* STL
* OBJ
* GLTF
* PLY

---

# 4. Output

Output format:

```yaml
metadata
geometry
topology
entities
relationships
manufacturing
quality
```

---

# 5. Entity Extraction

The engine should recognize every meaningful element in the model.

## 5.1 Bodies

Extract

* Body ID
* Name
* Volume
* Surface Area
* Mass
* Material
* Color
* Bounding Box
* Center of Mass
* Coordinate System

---

## 5.2 Faces

For every face

```yaml
id:
type:
area:
centroid:
normal:
orientation:
parent_body:
adjacent_faces:
```

Supported types

* Plane
* Cylinder
* Cone
* Sphere
* Torus
* NURBS
* BSpline
* Offset Surface
* Freeform Surface

---

## 5.3 Edges

For every edge

```yaml
id:
type:
length:
radius:
curve:
start_vertex:
end_vertex:
adjacent_faces:
```

Supported curves

* Line
* Circle
* Ellipse
* Arc
* BSpline
* Spline
* Helix

---

## 5.4 Vertices

Each vertex

```yaml
id:
position:
connected_edges:
connected_faces:
```

---

## 5.5 Loops

Detect

* Outer loops
* Inner loops
* Boundary loops

Each loop

```yaml
id:
type:
edge_ids:
face:
closed:
```

---

## 5.6 Shells

Extract

* Open
* Closed
* Number of faces
* Number of loops

---

# 6. Geometric Features

Instead of targeting specific feature types, identify all recognizable geometric features.

Possible feature classes include:

* Circular feature
* Cylindrical feature
* Rectangular feature
* Polygonal feature
* Revolved feature
* Extruded feature
* Lofted feature
* Swept feature
* Pattern feature
* Thin-wall feature
* Sheet metal feature
* Rib
* Pocket
* Slot
* Hole
* Boss
* Tab
* Flange
* Bend
* Fillet
* Chamfer
* Groove
* Notch
* Cutout
* Emboss
* Deboss
* Thread
* Keyway
* Lug
* Web
* Stiffener

Each detected feature should expose:

```yaml
id:
feature_type:
geometry:
parent_body:
parent_faces:
boundary:
center:
orientation:
parameters:
```

No feature type should receive special handling; all follow the same schema.

---

# 7. Global Geometry

Extract

* Bounding Box
* Convex Hull
* Oriented Bounding Box
* Surface Area
* Volume
* Principal Axes
* Inertia Tensor
* Center of Mass
* Maximum Extents
* Minimum Extents

---

# 8. Topology

Extract

* Bodies
* Faces
* Edges
* Vertices
* Loops
* Shells
* Connected Components
* Euler Characteristic
* Genus
* Boundary Components
* Open Edges
* Non-Manifold Edges

---

# 9. Spatial Relationships

Every entity should reference related entities.

Examples

```yaml
relationships:

  entity_104:

    adjacent_to:

      - entity_52

    intersects:

      - entity_11

    tangent_to:

      - entity_89

    concentric_with:

      - entity_92

    parallel_to:

      - entity_44

    perpendicular_to:

      - entity_7

    symmetric_to:

      - entity_101

    contains:

      - entity_130

    inside:

      - entity_3
```

---

# 10. Measurements

Every measurable entity should expose

* Position
* Orientation
* Length
* Width
* Height
* Radius
* Diameter
* Thickness
* Angle
* Area
* Volume
* Curvature
* Tolerance (if available)

---

# 11. Coordinate Representation

Every entity should expose

```yaml
position:

x:
y:
z:

orientation:

x:
y:
z:
```

Coordinates are always represented in model space.

---

# 12. Manufacturing Information

Extract

* Sheet thickness
* Bend sequence
* Draft angles
* Minimum wall thickness
* Hole spacing
* Tool accessibility
* Feature accessibility
* Manufacturing process hints

---

# 13. Quality Analysis

Identify

* Self intersections
* Duplicate geometry
* Invalid faces
* Degenerate edges
* Non-manifold geometry
* Open boundaries
* Small feature warnings

---

# 14. YAML Structure

```yaml
metadata

geometry

topology

entities

relationships

measurements

manufacturing

quality
```

Every entity has:

* Unique ID
* Type
* Geometry
* Parameters
* Relationships
* Measurements

---

# 15. Technical Architecture

Geometry Kernel

* OpenCascade (OCCT)

Geometry Processing

* pythonOCC
* Trimesh
* Open3D

Output

* PyYAML

Future Enhancements

* Graph database export
* JSON export
* Knowledge graph generation
* AI semantic embeddings
* Feature similarity search
* Automated CAD comparison
* Assembly-level understanding

---

# 16. Success Criteria

The generated YAML should fully describe a CAD model without requiring direct access to the original geometry for common analysis tasks. It should allow downstream systems to:

* Understand the complete geometric and topological structure.
* Query any entity and its properties.
* Traverse relationships between entities.
* Support engineering search, AI reasoning, manufacturing analysis, and reverse engineering.
