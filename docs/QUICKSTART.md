# Quick Start Guide

## Setup (One-time)

```bash
# 1. Create virtual environment
python3 -m venv venv

# 2. Activate it
source venv/bin/activate

# 3. Install dependencies
pip install trimesh scikit-image nibabel numpy pyvista allensdk
```

## For Morphing Videos (Recommended Settings)

### Mouse Cortex Surface
```bash
python3 extract_allen_brain.py --surface-model --vertices 50000 --output mouse_morph
```

### Rat Cortex Surface
```bash
python3 extract_waxholm_brain.py --surface-model --vertices 50000 --output rat_morph
```

## Output Location

All meshes are saved in organized folders:
- `output/obj/` - OBJ files (Unity, Blender, etc.)
- `output/ply/` - PLY files (smaller file size)
- `output/gii/` - GIFTI files (neuroimaging)

## What is --surface-model?

This flag extracts ONLY the cortical surface, excluding:
- ✗ Brainstem
- ✗ Cerebellum
- ✗ Optic nerve
- ✗ Subcortical structures
- ✗ White matter

Perfect for clean morphing visualizations!

## Common Commands

```bash
# List available structures (rat)
python3 extract_waxholm_brain.py --list-structures

# Combine specific structures
python3 extract_waxholm_brain.py --structure-ids 408 417 425 --vertices 50000 --output custom

# Higher quality (more vertices)
python3 extract_allen_brain.py --surface-model --vertices 100000 --output mouse_hires

# Lower quality (fewer vertices, faster)
python3 extract_allen_brain.py --surface-model --vertices 25000 --output mouse_low
```

## File Formats

| Format | Size | Use Case |
|--------|------|----------|
| OBJ | ~4 MB | Unity, Blender, general 3D |
| PLY | ~2 MB | Smaller file size |
| GIFTI | ~1.3 MB | Neuroimaging software |

## Next Steps

Read the full [README.md](README.md) for:
- Complete structure ID lists
- Advanced options
- Troubleshooting
- Technical details
