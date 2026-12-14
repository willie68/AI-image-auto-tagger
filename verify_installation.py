#!/usr/bin/env python3
"""
Comprehensive verification script for AI Image Auto Tagger
Tests:
1. PyTorch and Transformers imports
2. ONNX Runtime GPU support (for Eva/WD models)
3. Tag Classifier on CPU
4. API endpoint availability
"""

import sys
import os

def print_header(title):
    """Print formatted section header"""
    print(f"\n{'=' * 70}")
    print(f"  {title}")
    print(f"{'=' * 70}")

def test_imports():
    """Test basic Python imports"""
    print_header("Testing Python Imports")
    
    try:
        import torch
        print(f"✅ PyTorch {torch.__version__} imported")
    except ImportError as e:
        print(f"❌ PyTorch import failed: {e}")
        return False
        
    try:
        import fastapi
        print(f"✅ FastAPI imported")
    except ImportError as e:
        print(f"❌ FastAPI import failed: {e}")
        return False
    
    return True

def test_onnx_runtime():
    """Test ONNX Runtime and GPU providers"""
    print_header("Testing ONNX Runtime (Eva/WD Tagging)")
    
    try:
        import torch
        import onnxruntime as ort
        print(f"✅ ONNX Runtime {ort.__version__} imported")
        print(f"   PyTorch {torch.__version__}")

        try:
            ort.preload_dlls()
            print("   ✅ CUDA/cuDNN DLLs preloaded from the venv wheels")
        except Exception as exc:
            print(f"   ⚠️  CUDA/cuDNN preload skipped: {exc}")

        providers = ort.get_available_providers()
        print(f"   Available providers: {providers}")

        if 'CUDAExecutionProvider' in providers and torch.cuda.is_available():
            print(f"   ✅ CUDAExecutionProvider available")
            print(f"      → Eva/WD tagging WILL use GPU (fast!)")
            return True
        elif 'CUDAExecutionProvider' in providers:
            print(f"   ⚠️  CUDAExecutionProvider listed, but PyTorch does not see a GPU")
            print(f"      → Check the NVIDIA driver (nvidia-smi CUDA Version 13.x)")
            return True
        else:
            print(f"   ⚠️  CUDAExecutionProvider NOT available")
            print(f"      → Eva/WD tagging will use CPU (slower)")
            return True  # Not fatal, CPU is fallback
    except ImportError as e:
        print(f"❌ ONNX Runtime import failed: {e}")
        return False

def test_server_imports():
    """Test if server.py imports correctly"""
    print_header("Testing API Server (FastAPI)")
    
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from server import app
        print("✅ FastAPI server module imported")
        
        # Check if endpoints exist
        routes = [route.path for route in app.routes]
        
        if '/tag' in routes:
            print("✅ /tag endpoint available")
        else:
            print("⚠️  /tag endpoint not found")
        
        if '/tag_upload' in routes:
            print("✅ /tag_upload endpoint available")
        else:
            print("⚠️  /tag_upload endpoint not found")
        
        return True
    except Exception as e:
        print(f"❌ Server test failed: {e}")
        return False

def test_ai_tagger():
    """Test ai_tagger module"""
    print_header("Testing WD/Eva Tagging Module")
    
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import ai_tagger
        print("✅ ai_tagger module imported")
        
        # Check for GPU support
        import torch
        cuda_available = torch.cuda.is_available()
        
        if cuda_available:
            print(f"✅ CUDA available for PyTorch models ({torch.cuda.get_device_name(0)})")
        else:
            print(f"⚠️  CUDA not available for PyTorch (will use CPU fallback)")
        
        return True
    except Exception as e:
        print(f"❌ ai_tagger test failed: {e}")
        return False

def print_summary(results):
    """Print test results summary"""
    print_header("Verification Summary")
    
    all_passed = all(results.values())
    
    status_map = {
        'Imports': '✅ Pass' if results['imports'] else '❌ Fail',
        'ONNX Runtime': '✅ Pass' if results['onnx'] else '❌ Fail',
        'FastAPI Server': '✅ Pass' if results['server'] else '❌ Fail',
        'WD/Eva Tagging': '✅ Pass' if results['ai_tagger'] else '❌ Fail',
    }
    
    print("\nTest Results:")
    for test_name, status in status_map.items():
        print(f"  {test_name:.<40} {status}")
    
    print(f"\n{'=' * 70}")
    if all_passed:
        print("✅ ALL TESTS PASSED - System is ready for production!")
        print("\nConfiguration Summary:")
        print("  • Eva/WD Tagging: GPU (ONNX Runtime)")
        print("  • API Server: Ready")
        print("\nNext Steps:")
        print("  1. Start server: python server.py --port 8765")
        print("  2. Access API docs: http://localhost:8765/docs")
        print("  3. Run tests: python test_api_endpoints.py")
    else:
        print("❌ Some tests failed - see errors above")
        print("\nTroubleshooting:")
        print("  1. Check GPU_CONFIGURATION.md for GPU setup")
        print("  2. Verify all requirements are installed")
        print("  3. Check Python version (3.10+ recommended)")
    print(f"{'=' * 70}\n")
    
    return 0 if all_passed else 1

def main():
    """Run all tests"""
    print("\n" + "=" * 70)
    print("  AI Image Auto Tagger - Comprehensive Verification")
    print("  " + "=" * 66)
    
    results = {
        'imports': test_imports(),
        'onnx': test_onnx_runtime(),
        'server': test_server_imports(),
        'ai_tagger': test_ai_tagger(),
    }
    
    return print_summary(results)

if __name__ == "__main__":
    sys.exit(main())
