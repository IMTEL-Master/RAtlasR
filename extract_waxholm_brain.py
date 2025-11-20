#!/usr/bin/env python3
"""
Extract Waxholm Space Atlas of the Sprague Dawley Rat Brain mesh at high resolution.

This script downloads the Waxholm rat brain annotation volume and generates a
surface mesh suitable for morphing and visualization applications.

Dependencies:
    pip install trimesh scikit-image nibabel numpy pyvista

Usage:
    python extract_waxholm_brain.py
    python extract_waxholm_brain.py --vertices 500000 --output rat_brain
    python extract_waxholm_brain.py --smooth 5
"""

import argparse
import os
import sys
import gzip
import shutil
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes


def install_dependencies():
    """Print instructions for installing dependencies."""
    print("""
Required dependencies:
    pip install trimesh scikit-image nibabel numpy pyvista

Or using conda:
    conda install -c conda-forge trimesh scikit-image nibabel numpy pyvista
""")


def download_waxholm_atlas(version='v4.01', cache_dir='waxholm_cache'):
    """
    Download Waxholm Space Atlas annotation volume from NITRC.

    Args:
        version: Atlas version (default: v4.01)
        cache_dir: Directory to cache downloaded files

    Returns:
        annotation: 3D numpy array with structure IDs
        spacing: Voxel spacing in microns
        labels: Dictionary mapping structure IDs to names (if available)
    """
    import urllib.request
    import nibabel as nib
    import zipfile

    os.makedirs(cache_dir, exist_ok=True)

    # Waxholm atlas file URLs from NITRC
    # Note: NITRC returns ZIP files, not direct NIfTI files
    # Note: v4.01 ZIP actually contains v4 files inside
    atlas_urls = {
        'v4.01': {
            'url': 'https://www.nitrc.org/frs/download.php/12264/WHS_SD_rat_atlas_v4.01.nii.gz',
            'internal_version': 'v4',  # Files inside ZIP are labeled v4
        },
        'v4': {
            'url': 'https://www.nitrc.org/frs/download.php/11404/WHS_SD_rat_atlas_v4.nii.gz',
            'internal_version': 'v4',
        },
        'v3': {
            'url': 'https://www.nitrc.org/frs/download.php/10381/WHS_SD_rat_atlas_v3.nii.gz',
            'internal_version': 'v3',
        },
        'v2': {
            'url': 'https://www.nitrc.org/frs/download.php/9423/WHS_SD_rat_atlas_v2.nii.gz',
            'internal_version': 'v2',
        },
    }

    if version not in atlas_urls:
        print(f"Warning: Version {version} not found, using v4.01")
        version = 'v4.01'

    url = atlas_urls[version]['url']
    internal_version = atlas_urls[version]['internal_version']

    # NITRC serves files as ZIP archives
    zip_filename = f'WHS_SD_rat_atlas_{version}.zip'
    zip_filepath = os.path.join(cache_dir, zip_filename)

    # Files inside the ZIP use the internal version
    atlas_filename = f'WHS_SD_rat_atlas_{internal_version}.nii.gz'
    atlas_filepath = os.path.join(cache_dir, atlas_filename)

    label_filename = f'WHS_SD_rat_atlas_{internal_version}.label'
    label_filepath = os.path.join(cache_dir, label_filename)

    # Download and extract if not already cached
    if not os.path.exists(atlas_filepath):
        print(f"Downloading Waxholm Space Atlas {version}...")
        print(f"URL: {url}")

        try:
            # Download the file (which is actually a ZIP)
            request = urllib.request.Request(
                url,
                headers={'User-Agent': 'Mozilla/5.0 (compatible; WaxholmGetter/1.0)'}
            )
            with urllib.request.urlopen(request) as response:
                data = response.read()
                with open(zip_filepath, 'wb') as f:
                    f.write(data)

            print(f"Downloaded to: {zip_filepath}")

            # Check if it's a ZIP file and extract
            if zipfile.is_zipfile(zip_filepath):
                print("Extracting ZIP archive...")
                with zipfile.ZipFile(zip_filepath, 'r') as zip_ref:
                    # List contents
                    files = zip_ref.namelist()
                    print(f"Archive contains: {files}")

                    # Extract to cache directory
                    zip_ref.extractall(cache_dir)
                    print(f"Extracted files to: {cache_dir}")

                # Clean up ZIP file
                os.remove(zip_filepath)
            else:
                # If not a ZIP, rename to expected filename
                os.rename(zip_filepath, atlas_filepath)

        except Exception as e:
            print(f"Error downloading atlas: {e}")
            print("\nAlternative download instructions:")
            print(f"1. Visit: https://www.nitrc.org/projects/whs-sd-atlas")
            print(f"2. Download the atlas file manually")
            print(f"3. Extract and place files in: {cache_dir}/")
            print(f"   - {atlas_filename}")
            print(f"   - {label_filename}")
            sys.exit(1)
    else:
        print(f"Using cached file: {atlas_filepath}")

    # Parse label file if it exists
    labels = {}
    if os.path.exists(label_filepath):
        labels = parse_label_file(label_filepath)
        print(f"Loaded {len(labels)} structure labels")

    # Load NIfTI file
    print(f"Loading NIfTI file: {atlas_filepath}")
    nii = nib.load(atlas_filepath)
    annotation = np.asarray(nii.dataobj)

    # Get voxel spacing from header
    header = nii.header
    spacing = header.get_zooms()[:3]  # (x, y, z) in mm
    # Convert to microns
    spacing_um = tuple(s * 1000 for s in spacing)

    print(f"Annotation volume shape: {annotation.shape}")
    print(f"Voxel spacing: {spacing_um[0]:.1f} x {spacing_um[1]:.1f} x {spacing_um[2]:.1f} microns")
    print(f"Unique structures: {len(np.unique(annotation))}")

    return annotation, spacing_um, labels


def parse_label_file(filepath):
    """
    Parse ITK-SNAP label file format.

    Args:
        filepath: Path to .label file

    Returns:
        Dictionary mapping structure IDs to names
    """
    labels = {}

    try:
        with open(filepath, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if not line or line.startswith('#'):
                    continue

                # ITK-SNAP label format:
                # ID R G B A VIS MSH "Label Name"
                parts = line.split('"')
                if len(parts) >= 2:
                    # Extract ID from first part
                    first_part = parts[0].strip().split()
                    if first_part:
                        try:
                            structure_id = int(first_part[0])
                            structure_name = parts[1]
                            labels[structure_id] = structure_name
                        except (ValueError, IndexError):
                            continue
    except Exception as e:
        print(f"Warning: Error parsing label file: {e}")

    return labels


def create_brain_mask(annotation, structure_ids=None, surface_model=False):
    """
    Create binary mask for brain structure(s).

    Args:
        annotation: 3D annotation volume
        structure_ids: Single ID or list of structure IDs (None = whole brain)
        surface_model: If True, extract only surface/cortical structures

    Returns:
        mask: Binary 3D numpy array
    """
    if surface_model:
        # Cortical structures from Waxholm atlas v4
        structure_ids = [
            # Neocortex
            406,  # Secondary motor area
            407,  # Frontal association area 3
            408,  # Primary motor area
            409,  # Agranular insular cortex, ventral area
            410,  # Agranular insular cortex dorsal area
            414,  # Dysgranular insular cortex
            416,  # Granular insular cortex
            417,  # Primary somatosensory area, forelimb representation
            418,  # Primary somatosensory area, dysgranular zone
            420,  # Primary somatosensory area, face representation
            422,  # Secondary somatosensory area
            423,  # Primary somatosensory area, hindlimb representation
            424,  # Agranular insular cortex, posterior area
            425,  # Primary somatosensory area, barrel field
            429,  # Primary somatosensory area, trunk representation
            432,  # Parietal association cortex, lateral area
            433,  # Parietal association cortex, medial area
            436,  # Parietal association cortex, posterior area
            442,  # Primary visual area
            443,  # Secondary visual area, lateral part
            444,  # Temporal association cortex
            448,  # Secondary visual area, medial part
            151,  # Primary auditory area
            152,  # Secondary auditory area, dorsal part
            153,  # Secondary auditory area, ventral part
            77,   # Frontal association cortex
            # Cingulate cortex
            10,   # Cingulate area 2
            411,  # Cingulate area 1
            # Allocortex
            108,  # Postrhinal cortex
            112,  # Perirhinal area 35
            113,  # Perirhinal area 36
            114,  # Medial entorhinal cortex
            115,  # Lateral entorhinal cortex
            181,  # Piriform cortex, layer 1
            182,  # Piriform cortex, layer 2
            183,  # Piriform cortex, layer 3
        ]
        print(f"Creating mask for surface model ({len(structure_ids)} cortical regions)...")
    elif structure_ids is None:
        # For whole brain, include all non-zero voxels
        print("Creating mask for whole brain...")
        mask = annotation > 0
        voxel_count = np.sum(mask)
        print(f"Mask voxels: {voxel_count:,}")
        return mask.astype(np.float32)

    # Handle single ID or list of IDs
    if isinstance(structure_ids, int):
        structure_ids = [structure_ids]

    # Create combined mask for all specified structures
    mask = np.zeros_like(annotation, dtype=bool)
    for structure_id in structure_ids:
        structure_mask = annotation == structure_id
        mask |= structure_mask
        voxel_count = np.sum(structure_mask)
        if voxel_count > 0 and not surface_model:
            # Only print individual structures if not surface model
            print(f"  Structure {structure_id}: {voxel_count:,} voxels")

    total_voxels = np.sum(mask)
    print(f"Total mask voxels: {total_voxels:,}")

    if total_voxels == 0:
        print("Warning: No voxels found for specified structure(s)!")
        print("Available structure IDs:", sorted(np.unique(annotation))[:20], "...")

    return mask.astype(np.float32)


def generate_mesh(mask, spacing, level=0.5):
    """
    Generate surface mesh using marching cubes algorithm.

    Args:
        mask: Binary 3D volume
        spacing: Voxel spacing in microns (x, y, z)
        level: Isosurface level

    Returns:
        vertices: Nx3 array of vertex positions
        faces: Mx3 array of triangle indices
        normals: Nx3 array of vertex normals
    """
    print("Running marching cubes algorithm...")

    # Pad the mask with zeros on all sides to ensure marching cubes
    # generates a closed surface (fixes holes at volume boundaries)
    print("Padding mask to close boundary holes...")
    mask_padded = np.pad(mask, pad_width=1, mode='constant', constant_values=0)

    vertices, faces, normals, values = marching_cubes(
        mask_padded,
        level=level,
        spacing=spacing,
        allow_degenerate=False
    )

    # Adjust vertex positions to account for padding offset
    vertices = vertices - np.array(spacing)

    # Flip normals to point outward (fixes inside-out rendering in Unity)
    # Marching cubes generates normals pointing inward by default
    normals = -normals

    # Flip face winding order to match flipped normals
    faces = faces[:, ::-1]

    print(f"Raw mesh: {len(vertices):,} vertices, {len(faces):,} faces")

    return vertices, faces, normals


def smooth_mesh(mesh, iterations=5):
    """
    Apply Laplacian smoothing to reduce staircase artifacts.

    Args:
        mesh: trimesh.Trimesh object
        iterations: Number of smoothing iterations

    Returns:
        Smoothed mesh
    """
    import trimesh

    print(f"Applying Laplacian smoothing ({iterations} iterations)...")

    smoothed = trimesh.smoothing.filter_laplacian(
        mesh,
        iterations=iterations,
        lamb=0.5
    )

    return smoothed


def decimate_mesh(mesh, target_vertices):
    """
    Decimate mesh to target vertex count using quadric decimation.

    Args:
        mesh: trimesh.Trimesh object
        target_vertices: Target number of vertices

    Returns:
        Decimated mesh
    """
    current_vertices = len(mesh.vertices)

    if current_vertices <= target_vertices:
        print(f"Mesh already has {current_vertices:,} vertices (target: {target_vertices:,})")
        return mesh

    print(f"Decimating from {current_vertices:,} to {target_vertices:,} vertices...")

    # Calculate reduction ratio (between 0 and 1)
    reduction_ratio = 1.0 - (target_vertices / current_vertices)
    reduction_ratio = max(0.01, min(0.99, reduction_ratio))

    decimated = mesh.simplify_quadric_decimation(reduction_ratio)

    print(f"Decimated mesh: {len(decimated.vertices):,} vertices, {len(decimated.faces):,} faces")

    return decimated


def export_mesh(mesh, output_base, formats=None):
    """
    Export mesh to multiple file formats in organized directories.

    Args:
        mesh: trimesh.Trimesh object
        output_base: Base filename without extension
        formats: List of formats to export ('obj', 'ply', 'gii', 'fbx')
    """
    if formats is None:
        formats = ['obj', 'ply']

    exported = []

    # Create output directories
    output_dirs = {
        'obj': 'output/obj',
        'ply': 'output/ply',
        'gii': 'output/gii',
        'fbx': 'output/fbx'
    }

    for fmt in formats:
        # Create format-specific directory
        output_dir = output_dirs.get(fmt, 'output')
        os.makedirs(output_dir, exist_ok=True)

        # Get just the filename without any path
        filename = os.path.basename(output_base)
        filepath = os.path.join(output_dir, f"{filename}.{fmt}")

        try:
            if fmt == 'obj':
                mesh.export(filepath, file_type='obj')
                exported.append(filepath)
                print(f"Exported: {filepath}")

            elif fmt == 'ply':
                # Export as binary PLY for smaller file size
                mesh.export(filepath, file_type='ply')
                exported.append(filepath)
                print(f"Exported: {filepath}")

            elif fmt == 'gii':
                export_gifti(mesh, filepath)
                exported.append(filepath)
                print(f"Exported: {filepath}")

            elif fmt == 'fbx':
                try:
                    mesh.export(filepath, file_type='fbx')
                    exported.append(filepath)
                    print(f"Exported: {filepath}")
                except Exception as e:
                    print(f"FBX export failed: {e}")
                    print("Note: FBX export may require additional dependencies.")
                    print("Alternative: Import the OBJ/PLY file into Blender and export as FBX.")

        except Exception as e:
            print(f"Error exporting {fmt}: {e}")

    return exported


def export_gifti(mesh, filepath):
    """
    Export mesh to GIFTI format (.gii).

    Args:
        mesh: trimesh.Trimesh object
        filepath: Output filepath
    """
    import nibabel as nib

    # Create coordinate array (vertices)
    coords = nib.gifti.GiftiDataArray(
        data=mesh.vertices.astype(np.float32),
        intent='NIFTI_INTENT_POINTSET',
        datatype='NIFTI_TYPE_FLOAT32'
    )

    # Create triangle array (faces)
    triangles = nib.gifti.GiftiDataArray(
        data=mesh.faces.astype(np.int32),
        intent='NIFTI_INTENT_TRIANGLE',
        datatype='NIFTI_TYPE_INT32'
    )

    # Create GIFTI image
    gii = nib.gifti.GiftiImage()
    gii.add_gifti_data_array(coords)
    gii.add_gifti_data_array(triangles)

    # Add metadata
    gii.meta = nib.gifti.GiftiMetaData.from_dict({
        'AnatomicalStructurePrimary': 'CortexLeft',  # Generic label
        'GeometricType': 'Anatomical',
        'Description': 'Waxholm Space Atlas Sprague Dawley Rat Brain surface mesh'
    })

    nib.save(gii, filepath)


def print_mesh_stats(mesh):
    """Print mesh statistics."""
    print("\nMesh Statistics:")
    print(f"  Vertices: {len(mesh.vertices):,}")
    print(f"  Faces: {len(mesh.faces):,}")
    print(f"  Bounds: {mesh.bounds}")
    print(f"  Centroid: {mesh.centroid}")
    print(f"  Is watertight: {mesh.is_watertight}")
    print(f"  Volume: {mesh.volume:.2f} cubic microns")

    # Calculate file sizes
    obj_size = len(mesh.export(file_type='obj'))
    ply_size = len(mesh.export(file_type='ply'))
    print(f"  Estimated OBJ size: {obj_size / 1024 / 1024:.1f} MB")
    print(f"  Estimated PLY size: {ply_size / 1024 / 1024:.1f} MB")


def list_structures(labels):
    """Print available brain structures."""
    if not labels:
        print("No structure labels available.")
        return

    print("\nAvailable brain structures:")
    print("-" * 60)
    for structure_id in sorted(labels.keys()):
        print(f"  {structure_id:4d}: {labels[structure_id]}")
    print("-" * 60)
    print(f"Total: {len(labels)} structures")


def main():
    parser = argparse.ArgumentParser(
        description='Extract Waxholm Space Atlas of the Sprague Dawley Rat Brain mesh'
    )
    parser.add_argument(
        '--vertices', '-v',
        type=int,
        default=500000,
        help='Target number of vertices (default: 500000)'
    )
    parser.add_argument(
        '--version',
        type=str,
        default='v4.01',
        choices=['v2', 'v3', 'v4', 'v4.01'],
        help='Atlas version (default: v4.01)'
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='rat_brain',
        help='Output filename base (default: rat_brain)'
    )
    parser.add_argument(
        '--formats', '-f',
        type=str,
        nargs='+',
        default=['obj', 'ply', 'gii'],
        help='Output formats (default: obj ply gii)'
    )
    parser.add_argument(
        '--smooth', '-s',
        type=int,
        default=5,
        help='Smoothing iterations (default: 5)'
    )
    parser.add_argument(
        '--cache-dir',
        type=str,
        default='waxholm_cache',
        help='Cache directory for downloaded files'
    )
    parser.add_argument(
        '--structure-id',
        type=int,
        default=None,
        help='Structure ID (default: None = whole brain)'
    )
    parser.add_argument(
        '--structure-ids',
        type=int,
        nargs='+',
        default=None,
        help='Multiple structure IDs to combine (e.g., --structure-ids 408 417 425)'
    )
    parser.add_argument(
        '--surface-model',
        action='store_true',
        help='Extract only surface/cortical structures (excludes brainstem, subcortex, etc.)'
    )
    parser.add_argument(
        '--list-structures',
        action='store_true',
        help='List available brain structures and exit'
    )

    args = parser.parse_args()

    print("=" * 60)
    print("Waxholm Rat Brain Mesh Extractor")
    print("=" * 60)
    print(f"Atlas version: {args.version}")
    print(f"Target vertices: {args.vertices:,}")
    print(f"Output formats: {', '.join(args.formats)}")
    if args.surface_model:
        print("Mode: Surface model (cortex only)")
    elif args.structure_ids:
        print(f"Mode: Custom structures ({len(args.structure_ids)} regions)")
    elif args.structure_id is not None:
        print(f"Mode: Single structure (ID {args.structure_id})")
    else:
        print("Mode: Whole brain")
    print("=" * 60)

    try:
        import trimesh
    except ImportError:
        print("Error: trimesh not installed")
        install_dependencies()
        sys.exit(1)

    # Step 1: Download annotation volume
    print("\n[1/5] Downloading annotation volume...")

    annotation, spacing, labels = download_waxholm_atlas(
        args.version,
        args.cache_dir
    )

    # If user wants to list structures, do that and exit
    if args.list_structures:
        list_structures(labels)
        if not labels:
            print("\nUnique structure IDs in atlas:")
            unique_ids = sorted(np.unique(annotation))
            print(f"  {unique_ids[:30]}...")
            print(f"  Total: {len(unique_ids)} unique IDs")
        sys.exit(0)

    # Step 2: Create brain mask
    print("\n[2/5] Creating brain mask...")

    # Determine which structures to extract
    if args.surface_model:
        mask = create_brain_mask(annotation, surface_model=True)
    elif args.structure_ids:
        mask = create_brain_mask(annotation, structure_ids=args.structure_ids)
    elif args.structure_id is not None:
        mask = create_brain_mask(annotation, structure_ids=args.structure_id)
    else:
        mask = create_brain_mask(annotation, structure_ids=None)

    # Free memory
    del annotation

    # Step 3: Generate mesh
    print("\n[3/5] Generating mesh...")
    vertices, faces, normals = generate_mesh(mask, spacing)

    # Free memory
    del mask

    # Create trimesh object
    import trimesh
    mesh = trimesh.Trimesh(
        vertices=vertices,
        faces=faces,
        vertex_normals=normals
    )

    # Step 4: Smooth and decimate
    print("\n[4/5] Smoothing and decimating...")

    if args.smooth > 0:
        mesh = smooth_mesh(mesh, args.smooth)

    mesh = decimate_mesh(mesh, args.vertices)

    # Print statistics
    print_mesh_stats(mesh)

    # Step 5: Export
    print("\n[5/5] Exporting mesh files...")

    # Create output directory if needed
    output_path = Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)

    exported = export_mesh(mesh, args.output, args.formats)

    print("\n" + "=" * 60)
    print("Complete!")
    print(f"Exported {len(exported)} file(s):")
    for f in exported:
        size = os.path.getsize(f) / 1024 / 1024
        print(f"  - {f} ({size:.1f} MB)")
    print("=" * 60)

    return mesh


if __name__ == '__main__':
    main()
