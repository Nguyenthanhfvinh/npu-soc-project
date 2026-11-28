"""V0 core boundaries and explicitly separate CPU postprocessing."""
from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model'))
from npu_reference import (gemm_int8,validate_shape,bias_add,requantize_int8,
    conv2d_valid_im2col,maxpool2d_int8,argmax_1d,vector_relu_int8,K_TILE,MAX_K,MAX_ACTIONS)


class V0Tests(unittest.TestCase):
    def test_raw_result_only(self):
        a=np.array([[127,-128]],dtype=np.int8);b=np.array([[127],[-128]],dtype=np.int8)
        result=gemm_int8(a,b)
        self.assertEqual(result.dtype,np.int32);self.assertEqual(result.tolist(),[[32513]])
    def test_old_fused_api_rejected(self):
        a=np.ones((1,1),dtype=np.int8)
        with self.assertRaises(TypeError):gemm_int8(a,a,bias=np.array([1],dtype=np.int32))
        with self.assertRaises(TypeError):gemm_int8(a,a,shift=7)
    def test_k4096_signed_extremes(self):
        for av,bv in [(-128,-128),(-128,127),(127,127)]:
            self.assertEqual(int(gemm_int8(np.full((1,4096),av,dtype=np.int8),np.full((4096,1),bv,dtype=np.int8))[0,0]),4096*av*bv)
    def test_contract_constants(self):
        self.assertEqual((K_TILE,MAX_K,MAX_ACTIONS),(64,4096,65536))
    def test_k_chunk_cancellation_and_tails(self):
        a=np.ones((3,65),dtype=np.int8);b=np.ones((65,9),dtype=np.int8);b[:64]*=-1
        np.testing.assert_array_equal(gemm_int8(a,b),np.full((3,9),-63,dtype=np.int32))
    def test_exact_action_cap(self):self.assertEqual(validate_shape(128,256,2688),65536)
    def test_cap_exceeded(self):
        for shape in [(128,256,2689),(1024,256,4096)]:
            with self.assertRaises(ValueError):validate_shape(*shape)
    def test_bad_dimensions(self):
        for shape in [(0,1,1),(1,0,1),(1,1,0),(1025,1,1),(1,257,1),(1,1,4097),(True,1,1)]:
            with self.assertRaises(ValueError):validate_shape(*shape)
    def test_signed_dtype_required(self):
        for dtype in [np.uint8,np.int16,np.float32]:
            with self.assertRaises(ValueError):gemm_int8(np.ones((1,1),dtype=dtype),np.ones((1,1),dtype=np.int8))
    def test_empty_ragged_and_k_mismatch(self):
        for a,b in [(np.empty((0,2),dtype=np.int8),np.ones((2,1),dtype=np.int8)),
                    (np.ones((1,2),dtype=np.int8),np.ones((3,1),dtype=np.int8))]:
            with self.assertRaises(ValueError):gemm_int8(a,b)
    def test_bias_is_separate(self):
        raw=np.array([[4,-4]],dtype=np.int32);bias=np.array([1,-1],dtype=np.int32)
        np.testing.assert_array_equal(bias_add(raw,bias),[[5,-5]]);np.testing.assert_array_equal(raw,[[4,-4]])
    def test_bias_bounds(self):
        for bias in [np.array([1073741825],dtype=np.int32),np.array([1],dtype=np.int64)]:
            with self.assertRaises(ValueError):bias_add(np.array([[0]],dtype=np.int32),bias)
    def test_bias_overflow(self):
        with self.assertRaises(OverflowError):bias_add(np.array([[2147483647]],dtype=np.int32),np.array([1],dtype=np.int32))
    def test_cpu_round_half_away_and_saturation(self):
        x=np.array([[-257,-255,-3,-1,0,1,3,253,255,257]],dtype=np.int32)
        np.testing.assert_array_equal(requantize_int8(x,1<<30,31),[[-128,-128,-2,-1,0,1,2,127,127,127]])
    def test_cpu_relu(self):
        np.testing.assert_array_equal(requantize_int8(np.array([[-3,3]],dtype=np.int32),1<<30,31,relu=True),[[0,2]])
    def test_requant_validation(self):
        for m,s in [(0,31),(1<<31,31),(1<<30,30),(1<<30,63),(True,31)]:
            with self.assertRaises(ValueError):requantize_int8(np.array([1],dtype=np.int32),m,s)
    def test_final_logits_argmax_tie(self):self.assertEqual(argmax_1d(np.array([100000,100000,-1],dtype=np.int32)),0)
    def test_pool_and_relu(self):
        x=np.array([[[-9],[-7]],[[-4],[-5]]],dtype=np.int8)
        self.assertEqual(maxpool2d_int8(x).tolist(),[[[-4]]]);self.assertEqual(vector_relu_int8(x).max(),0)
    def test_raw_conv_lowering(self):
        x=np.full((4,4,1),127,dtype=np.int8);w=np.full((3,3,1,2),127,dtype=np.int8)
        out=conv2d_valid_im2col(x,w);self.assertEqual(out.dtype,np.int32)
        np.testing.assert_array_equal(out,np.full((2,2,2),9*127*127,dtype=np.int32))
    def test_independent_p301_vectors(self):
        import json
        root=Path(__file__).resolve().parents[3]/'p3/01_golden_model_vectors/vectors'
        for name in json.loads((root/'index.json').read_text())['cases']:
            data=json.loads((root/name/'case.json').read_text());a=np.array(data['a'],dtype=np.int8);b=np.array(data['b'],dtype=np.int8)
            np.testing.assert_array_equal(gemm_int8(a,b),np.array(data['expected_c'],dtype=np.int32))


if __name__=='__main__':unittest.main(verbosity=2)
