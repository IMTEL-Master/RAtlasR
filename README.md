# Brain Atlas Mesh Extractor

Extract high-resolution 3D surface meshes from the Allen Mouse Brain Atlas and Waxholm Rat Brain Atlas.

## Features

- Extract whole brain or specific structures
- Surface-model mode for cortex-only meshes (perfect for morphing videos)
- High-quality mesh decimation (default: 500k vertices)
- Multiple export formats: OBJ, PLY, GIFTI
- Automatic normal correction for Unity/game engines
- Organized output structure

## Setup

### 1. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# or
venv\Scripts\activate  # On Windows
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

## Usage

### Allen Mouse Brain

```bash
# Surface model (isocortex only) - perfect for morphing
python3 extract_allen_brain.py --surface-model --vertices 50000 --output mouse_cortex

# Whole brain
python3 extract_allen_brain.py --vertices 500000 --output mouse_brain

# Custom structures (e.g., isocortex + hippocampus)
python3 extract_allen_brain.py --structure-ids 315 1089 --output mouse_custom

# Single structure
python3 extract_allen_brain.py --structure-id 315 --output mouse_isocortex
```

### Waxholm Rat Brain

```bash
# Surface model (cortex only) - perfect for morphing
python3 extract_waxholm_brain.py --surface-model --vertices 50000 --output rat_cortex

# Whole brain
python3 extract_waxholm_brain.py --vertices 500000 --output rat_brain

# List available structures
python3 extract_waxholm_brain.py --list-structures

# Custom structures (e.g., motor + somatosensory cortex)
python3 extract_waxholm_brain.py --structure-ids 408 417 420 425 --output rat_motor_sensory
```

## Output Structure

All meshes are saved in organized directories:

```
output/
├── obj/          # Wavefront OBJ files
├── ply/          # Binary PLY files
└── gii/          # GIFTI neuroimaging format
```

## Command-Line Options

### Common Options (Both Scripts)

| Option | Description |
|--------|-------------|
| `--vertices`, `-v` | Target vertex count (default: 500000) |
| `--output`, `-o` | Output filename base (default: mouse_brain / rat_brain) |
| `--formats`, `-f` | Export formats: obj, ply, gii (default: all three) |
| `--smooth`, `-s` | Smoothing iterations (default: 5) |
| `--surface-model` | Extract only surface/cortical structures |
| `--structure-id` | Single structure ID to extract |
| `--structure-ids` | Multiple structure IDs to combine |

### Mouse-Specific Options

| Option | Description |
|--------|-------------|
| `--resolution`, `-r` | Volume resolution: 10, 25, 50, 100 microns (default: 10) |
| `--cache-dir` | Cache directory (default: allen_cache) |
| `--no-sdk` | Download without Allen SDK |

### Rat-Specific Options

| Option | Description |
|--------|-------------|
| `--version` | Atlas version: v2, v3, v4, v4.01 (default: v4.01) |
| `--cache-dir` | Cache directory (default: waxholm_cache) |
| `--list-structures` | List available structures and exit |

## Structure IDs Reference

### Allen Mouse Brain (CCF 2017)

#### Surface Model
- **315** - Isocortex (all cortical areas and layers)

#### Major Regions
| ID | Structure |
|----|-----------|
| 997 | Whole brain (root) |
| 315 | Isocortex |
| 1089 | Hippocampal formation |
| 477 | Striatum |
| 803 | Thalamus |
| 1097 | Hypothalamus |
| 313 | Midbrain |
| 771 | Pons |
| 354 | Medulla |
| 512 | Cerebellum |

#### Isocortex Subregions
| ID | Structure |
|----|-----------|
| 500 | Somatomotor areas |
| 894 | Somatosensory areas |
| 669 | Visual areas |
| 247 | Auditory areas |
| 922 | Gustatory areas |
| 541 | Visceral areas |
| 972 | Temporal association areas |
| 315 | Prefrontal cortex |

### Waxholm Rat Brain (v4.01)

#### Surface Model (36 cortical structures)

**Neocortex:**
| ID | Structure |
|----|-----------|
| 406 | Secondary motor area |
| 407 | Frontal association area 3 |
| 408 | Primary motor area |
| 417 | Primary somatosensory area, forelimb |
| 418 | Primary somatosensory area, dysgranular zone |
| 420 | Primary somatosensory area, face |
| 422 | Secondary somatosensory area |
| 423 | Primary somatosensory area, hindlimb |
| 425 | Primary somatosensory area, barrel field |
| 429 | Primary somatosensory area, trunk |
| 432 | Parietal association cortex, lateral |
| 433 | Parietal association cortex, medial |
| 436 | Parietal association cortex, posterior |
| 442 | Primary visual area |
| 443 | Secondary visual area, lateral |
| 444 | Temporal association cortex |
| 448 | Secondary visual area, medial |
| 151 | Primary auditory area |
| 152 | Secondary auditory area, dorsal |
| 153 | Secondary auditory area, ventral |
| 77 | Frontal association cortex |

**Cingulate Cortex:**
| ID | Structure |
|----|-----------|
| 10 | Cingulate area 2 |
| 411 | Cingulate area 1 |

**Insular Cortex:**
| ID | Structure |
|----|-----------|
| 409 | Agranular insular cortex, ventral |
| 410 | Agranular insular cortex, dorsal |
| 414 | Dysgranular insular cortex |
| 416 | Granular insular cortex |
| 424 | Agranular insular cortex, posterior |

**Allocortex:**
| ID | Structure |
|----|-----------|
| 108 | Postrhinal cortex |
| 112 | Perirhinal area 35 |
| 113 | Perirhinal area 36 |
| 114 | Medial entorhinal cortex |
| 115 | Lateral entorhinal cortex |
| 181 | Piriform cortex, layer 1 |
| 182 | Piriform cortex, layer 2 |
| 183 | Piriform cortex, layer 3 |

#### Other Major Structures
| ID | Structure |
|----|-----------|
| 0 | Whole brain (all non-zero voxels) |
| 95 | Cornu ammonis 3 (hippocampus) |
| 96 | Dentate gyrus |
| 97 | Cornu ammonis 2 |
| 98 | Cornu ammonis 1 |
| 47 | Brainstem |
| 41 | Optic nerve |
| 5 | Cerebellum |

## Examples

### For Morphing Videos

```bash
# Mouse cortex at 50k vertices (smooth, lightweight)
python3 extract_allen_brain.py --surface-model --vertices 50000 --smooth 10 --output mouse_morph

# Rat cortex at 50k vertices
python3 extract_waxholm_brain.py --surface-model --vertices 50000 --smooth 10 --output rat_morph
```

### High-Resolution Whole Brain

```bash
# Mouse brain at 1M vertices
python3 extract_allen_brain.py --vertices 1000000 --resolution 10 --output mouse_hires

# Rat brain at 1M vertices
python3 extract_waxholm_brain.py --vertices 1000000 --output rat_hires
```

### Specific Brain Regions

```bash
# Mouse hippocampus only
python3 extract_allen_brain.py --structure-id 1089 --vertices 100000 --output mouse_hippocampus

# Rat motor and sensory cortex
python3 extract_waxholm_brain.py \
  --structure-ids 408 417 420 422 423 425 429 \
  --vertices 100000 \
  --output rat_sensorimotor
```

## Technical Details

### Pipeline

1. **Download** - Fetch annotation volume from Allen Institute or NITRC
2. **Mask** - Create binary mask for selected structures
3. **Generate** - Run marching cubes algorithm to create surface mesh
4. **Smooth** - Apply Laplacian smoothing (reduces voxel artifacts)
5. **Decimate** - Reduce to target vertex count using quadric decimation
6. **Export** - Save to OBJ, PLY, and GIFTI formats

### Mesh Quality

- **Normals**: Automatically flipped to point outward (Unity-compatible)
- **Topology**: Optimized with quadric error metrics
- **Smoothing**: Laplacian filter (λ=0.5, default 5 iterations)
- **Closed surface**: Automatic padding to eliminate boundary holes

### Resolutions

**Allen Mouse Brain:**
- 10 μm: ~1.3M vertices (high detail)
- 25 μm: ~500k vertices (good balance)
- 50 μm: ~200k vertices (fast)
- 100 μm: ~50k vertices (preview)

**Waxholm Rat Brain:**
- Fixed 39 μm resolution
- Whole brain: ~2.5M vertices (before decimation)
- Cortex only: ~1M vertices (before decimation)

## Troubleshooting

### "ModuleNotFoundError: No module named 'numpy'"

Activate the virtual environment:
```bash
source venv/bin/activate  # macOS/Linux
```

### "Mesh is see-through from outside in Unity"

This has been fixed in the latest version. Re-run the extraction. The normals are now automatically corrected.

### "File too large for Unity"

Reduce the vertex count:
```bash
python3 extract_allen_brain.py --surface-model --vertices 25000 --output mouse_low
```

### Allen SDK download fails

Use direct download mode:
```bash
python3 extract_allen_brain.py --no-sdk --output mouse_brain
```

## Citation

If you use these tools in your research, please cite:

**Allen Mouse Brain Atlas:**
- Wang et al. (2020). The Allen Mouse Brain Common Coordinate Framework: A 3D Reference Atlas. Cell, 181(4), 936-953.

**Waxholm Rat Brain Atlas:**
- Papp et al. (2014). Waxholm Space atlas of the Sprague Dawley rat brain. NeuroImage, 97, 374-386.

## License

MIT License - See individual atlas data licenses for usage restrictions.

## Support

For issues or questions:
- Create an issue on GitHub
- Check existing issues for solutions
- Review the troubleshooting section above
