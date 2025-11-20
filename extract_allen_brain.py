#!/usr/bin/env python3
"""
Extract Allen Mouse Brain Atlas mesh at high resolution (~500k vertices).

This script downloads the Allen CCF annotation volume and generates a
surface mesh suitable for morphing and visualization applications.

Dependencies:
    pip install allensdk trimesh scikit-image nibabel numpy nrrd pyvista

Usage:
    python extract_allen_brain.py
    python extract_allen_brain.py --vertices 500000 --output brain
    python extract_allen_brain.py --resolution 10 --smooth 5
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes


def install_dependencies():
    """Print instructions for installing dependencies."""
    print("""
Required dependencies:
    pip install allensdk trimesh scikit-image nibabel numpy nrrd pyvista

Or using conda:
    conda install -c conda-forge allensdk trimesh scikit-image nibabel numpy pyvista
    pip install nrrd
""")


def download_annotation_volume(resolution=50, cache_dir='allen_cache'):
    """
    Download Allen CCF annotation volume using Allen SDK.

    Args:
        resolution: Volume resolution in microns (10, 25, 50, or 100)
        cache_dir: Directory to cache downloaded files

    Returns:
        annotation: 3D numpy array with structure IDs
        structure_tree: Structure tree for looking up brain regions
    """
    from allensdk.core.reference_space_cache import ReferenceSpaceCache

    print(f"Downloading {resolution}-micron annotation volume...")
    print(f"Cache directory: {cache_dir}")

    # Initialize reference space cache
    rspc = ReferenceSpaceCache(
        resolution=resolution,
        reference_space_key='annotation/ccf_2017',
        manifest=os.path.join(cache_dir, 'manifest.json')
    )

    # Download annotation volume
    annotation, meta = rspc.get_annotation_volume()
    print(f"Annotation volume shape: {annotation.shape}")
    print(f"Unique structures: {len(np.unique(annotation))}")

    # Get structure tree
    structure_tree = rspc.get_structure_tree()

    return annotation, structure_tree, resolution


def download_annotation_direct(resolution=50, cache_dir='allen_cache'):
    """
    Alternative: Download annotation volume directly without Allen SDK.

    Args:
        resolution: Volume resolution in microns
        cache_dir: Directory to cache downloaded files

    Returns:
        annotation: 3D numpy array with structure IDs
    """
    import urllib.request
    import nrrd

    os.makedirs(cache_dir, exist_ok=True)

    url = f"http://download.alleninstitute.org/informatics-archive/current-release/mouse_ccf/annotation/ccf_2017/annotation_{resolution}.nrrd"
    filepath = os.path.join(cache_dir, f'annotation_{resolution}.nrrd')

    if not os.path.exists(filepath):
        print(f"Downloading {resolution}-micron annotation from Allen Institute...")
        print(f"URL: {url}")
        urllib.request.urlretrieve(url, filepath)
        print(f"Downloaded to: {filepath}")
    else:
        print(f"Using cached file: {filepath}")

    annotation, header = nrrd.read(filepath)
    print(f"Annotation volume shape: {annotation.shape}")

    return annotation, resolution


def create_brain_mask(annotation, structure_ids=None, surface_model=False, structure_tree=None):
    """
    Create binary mask for brain structure(s).

    Args:
        annotation: 3D annotation volume
        structure_ids: Single ID or list of structure IDs (None = whole brain)
        surface_model: If True, extract only surface/cortical structures
        structure_tree: Allen structure tree (for hierarchical extraction)

    Returns:
        mask: Binary 3D numpy array
    """
    if surface_model:
        # Isocortex structure ID (includes all cortical areas and layers)
        structure_ids = [315]
        print("Creating mask for surface model (isocortex)...")

        # If we have structure tree, get all descendants of isocortex
        if structure_tree is not None:
            try:
                isocortex_and_descendants = structure_tree.descendant_ids([315])[0]
                structure_ids = isocortex_and_descendants
                print(f"  Including {len(structure_ids)} cortical structures")
            except:
                # Fallback to just isocortex if tree lookup fails
                pass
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

    # Calculate target face count (approximately 2 faces per vertex)
    target_faces = target_vertices * 2
    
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

    Note: This creates a surface GIFTI file, but it's not a true FreeSurfer
    surface since FreeSurfer doesn't support mouse brains.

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
        'Description': 'Allen Mouse Brain CCF surface mesh'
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


def main():
    parser = argparse.ArgumentParser(
        description='Extract Allen Mouse Brain Atlas mesh at high resolution'
    )
    parser.add_argument(
        '--vertices', '-v',
        type=int,
        default=500000,
        help='Target number of vertices (default: 500000)'
    )
    parser.add_argument(
        '--resolution', '-r',
        type=int,
        default=10,
        choices=[10, 25, 50, 100],
        help='Annotation volume resolution in microns (default: 10)'
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='mouse_brain',
        help='Output filename base (default: mouse_brain)'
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
        default='allen_cache',
        help='Cache directory for downloaded files'
    )
    parser.add_argument(
        '--structure-id',
        type=int,
        default=None,
        help='Allen structure ID (default: None = whole brain)'
    )
    parser.add_argument(
        '--structure-ids',
        type=int,
        nargs='+',
        default=None,
        help='Multiple structure IDs to combine (e.g., --structure-ids 315 453)'
    )
    parser.add_argument(
        '--surface-model',
        action='store_true',
        help='Extract only surface/cortical structures (isocortex, ID 315)'
    )
    parser.add_argument(
        '--no-sdk',
        action='store_true',
        help='Download directly without Allen SDK'
    )

    args = parser.parse_args()

    print("=" * 60)
    print("Allen Mouse Brain Mesh Extractor")
    print("=" * 60)
    print(f"Target vertices: {args.vertices:,}")
    print(f"Resolution: {args.resolution} microns")
    print(f"Output formats: {', '.join(args.formats)}")
    if args.surface_model:
        print("Mode: Surface model (isocortex only)")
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

    if args.no_sdk:
        annotation, resolution = download_annotation_direct(
            args.resolution,
            args.cache_dir
        )
        structure_tree = None
    else:
        try:
            annotation, structure_tree, resolution = download_annotation_volume(
                args.resolution,
                args.cache_dir
            )
        except ImportError:
            print("Allen SDK not found, falling back to direct download...")
            annotation, resolution = download_annotation_direct(
                args.resolution,
                args.cache_dir
            )
            structure_tree = None

    # Step 2: Create brain mask
    print("\n[2/5] Creating brain mask...")

    # Determine which structures to extract
    if args.surface_model:
        mask = create_brain_mask(annotation, surface_model=True, structure_tree=structure_tree)
    elif args.structure_ids:
        mask = create_brain_mask(annotation, structure_ids=args.structure_ids, structure_tree=structure_tree)
    elif args.structure_id is not None:
        mask = create_brain_mask(annotation, structure_ids=args.structure_id, structure_tree=structure_tree)
    else:
        mask = create_brain_mask(annotation, structure_ids=None, structure_tree=structure_tree)

    # Free memory
    del annotation

    # Step 3: Generate mesh
    print("\n[3/5] Generating mesh...")
    spacing = (resolution, resolution, resolution)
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
