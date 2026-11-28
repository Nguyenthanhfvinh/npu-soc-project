import random
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import compute_timing_reference as c

class TimingTests(unittest.TestCase):
    def test_signed_mac_single(self):
        out,cycles,trace=c.run_gemm([[-128]], [[-128]])
        self.assertEqual(out,[[16384]])
        self.assertEqual(cycles,c.expected_cycles(1,1,1))
        self.assertEqual(trace[0].useful_macs,1)

    def test_k_edges(self):
        for k in (1,9,63,64,65,128,1352):
            with self.subTest(k=k):
                a=[[(-1)**(i%2)*3 for i in range(k)]]
                b=[[2,-4] for _ in range(k)]
                v,cycles,_=c.run_gemm(a,b)
                self.assertEqual(v,c.golden(a,b))
                self.assertEqual(cycles,c.expected_cycles(1,2,k))

    def test_mn_tails(self):
        rng=random.Random(42)
        for m,n,k in ((1,10,9),(9,1,65),(17,19,21),(8,8,64),(8,9,1),(1,10,1352)):
            with self.subTest(m=m,n=n,k=k):
                a=[[rng.randint(-128,127) for _ in range(k)] for _ in range(m)]
                b=[[rng.randint(-128,127) for _ in range(n)] for _ in range(k)]
                got,cyc,chunk=c.run_gemm(a,b)
                self.assertEqual(got,c.golden(a,b))
                self.assertEqual(cyc,c.expected_cycles(m,n,k))
                self.assertEqual(sum(x.useful_macs for x in chunk),m*n*k)

    def test_dirty_padding_mask(self):
        wave=c.TileWave(1,1)
        aa=bytearray([1]*512); bb=bytearray([1]*512)
        # All padding is deliberately DIRTY. Only A00 and B00 are logically valid.
        wave.run_chunk(bytes(aa),bytes(bb),1)
        packed=wave.collect_packed()
        arr=struct.unpack('<64i',packed)
        self.assertEqual(arr[0],1)
        self.assertEqual(arr[1:], (0,)*63)

    def test_stalls_hold_pipeline(self):
        a=[[3,-1,2,4,8,-2,7,5],[6,0,1,-3,2,1,4,-9]]
        b=[[1,2,3] for _ in range(8)]
        ref,base,_=c.run_gemm(a,b)
        got,stalled,trs=c.run_gemm(a,b,{(0,0):{0,2,4,6,14,21}})
        self.assertEqual(got,ref)
        self.assertEqual(stalled,base+6)
        self.assertEqual(trs[0].cycles_stall,6)

    def test_keep_acc_across_chunks(self):
        a=[[1]*65]; b=[[1] for _ in range(65)]
        v,cyc,tr=c.run_gemm(a,b)
        self.assertEqual(v,[[65]])
        self.assertEqual([x.valid_k for x in tr],[64,1])
        self.assertEqual(cyc,c.expected_cycles(1,1,65))

    def test_4096_extreme(self):
        a=[[-128]*4096]; b=[[-128] for _ in range(4096)]
        val,cyc,_=c.run_gemm(a,b)
        self.assertEqual(val,[[67108864]])
        self.assertEqual(cyc,c.expected_cycles(1,1,4096))

    def test_sync_ram_latency_and_busy(self):
        ram=c.SyncTileRAM(bytes([1]*512))
        ram.request(0)
        with self.assertRaises(ValueError):ram.take()  # not combinational
        with self.assertRaises(ValueError):ram.request(1)
        ram.tick()
        with self.assertRaises(ValueError):ram.request(1)
        self.assertEqual(ram.take(),(1,)*8)
        ram.request(1);ram.tick();self.assertEqual(ram.take(),(1,)*8)
        self.assertEqual(ram.read_count,2)

    def test_two_independent_ports(self):
        a=c.SyncTileRAM(bytes([1]*512));b=c.SyncTileRAM(bytes([2]*512))
        a.request(0);b.request(0);a.tick();b.tick()
        self.assertEqual(a.take(),(1,)*8);self.assertEqual(b.take(),(2,)*8)

    def test_collector_writes_all_padding_zero(self):
        tile=c.TileWave(1,2)
        ap=bytes([2]*512);bp=bytes([3]*512)
        tile.run_chunk(ap,bp,1)
        out=struct.unpack('<64i',tile.collect_packed())
        self.assertEqual(len(tile.collector_writes),32)
        self.assertEqual([addr for addr,_ in tile.collector_writes],list(range(32)))
        self.assertTrue(all(len(word)==8 for _,word in tile.collector_writes))
        self.assertEqual(out[0:2],(6,6))
        self.assertEqual(out[2:],(0,)*62)

    def test_invalid_data(self):
        for v in (0.5,128,-129,True,'2',None):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):c.run_gemm([[v]],[[1]])
        for a,b in (([],[[1]]),([[1]],[]),([[1,2]],[[1]]),([[1],[]],[[1]])):
            with self.assertRaises(ValueError):c.run_gemm(a,b)

    def test_bad_stalls(self):
        tile=c.TileWave(1,1)
        for ticks in ({-1},{15},{0.5},[1],{True}):
            with self.subTest(ticks=str(ticks)):
                with self.assertRaises(ValueError):tile.run_chunk(bytes(512),bytes(512),1,ticks)

    def test_invalid_ram_and_chunk(self):
        with self.assertRaises(ValueError):c.SyncTileRAM(bytes(511))
        for k in (0,65,1.0,True):
            with self.assertRaises(ValueError):c.TileWave(1,1).run_chunk(bytes(512),bytes(512),k)
        with self.assertRaises(ValueError):c.run_gemm([[1]*4097],[[1] for _ in range(4097)])

    def test_perf_formula_and_stall_count(self):
        self.assertEqual(c.expected_cycles(1,10,1352),3430)
        self.assertEqual(c.expected_cycles(676,8,9),85*(1+9+14+1+32))
        self.assertEqual(c.expected_cycles(1,1,64,3),1+64+14+1+32+3)

if __name__=='__main__':unittest.main()
