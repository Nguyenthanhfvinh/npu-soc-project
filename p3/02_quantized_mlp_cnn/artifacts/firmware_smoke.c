#include "firmware_vectors.h"
#include <inttypes.h>
#include <stdio.h>
static uint32_t feed(uint32_t h, uint8_t b) { return (h ^ b) * UINT32_C(16777619); }
int main(void) { uint32_t h = UINT32_C(2166136261);
for (size_t i=0;i<78400;++i) h=feed(h,(uint8_t)p302_mlp_weights1[i]);
for (size_t i=0;i<100;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_bias1[i]>>(8*b)));
for (size_t i=0;i<1000;++i) h=feed(h,(uint8_t)p302_mlp_weights2[i]);
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_bias2[i]>>(8*b)));
for (size_t i=0;i<72;++i) h=feed(h,(uint8_t)p302_cnn_conv_weights[i]);
for (size_t i=0;i<8;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_conv_bias[i]>>(8*b)));
for (size_t i=0;i<13520;++i) h=feed(h,(uint8_t)p302_cnn_fc_weights[i]);
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_fc_bias[i]>>(8*b)));
for (size_t i=0;i<784;++i) h=feed(h,(uint8_t)p302_mlp_b1_input[i]);
for (size_t i=0;i<784;++i) h=feed(h,(uint8_t)p302_mlp_b1_expected_input[i]);
for (size_t i=0;i<100;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_fc1_raw[i]>>(8*b)));
for (size_t i=0;i<100;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_fc1_biased[i]>>(8*b)));
for (size_t i=0;i<100;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_fc1_rounded[i]>>(8*b)));
for (size_t i=0;i<100;++i) h=feed(h,(uint8_t)p302_mlp_b1_expected_fc1_quant[i]);
for (size_t i=0;i<100;++i) h=feed(h,(uint8_t)p302_mlp_b1_expected_fc1_relu[i]);
for (size_t i=0;i<100;++i) h=feed(h,(uint8_t)p302_mlp_b1_expected_fc2_input[i]);
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_fc2_raw[i]>>(8*b)));
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_fc2_logits[i]>>(8*b)));
for (size_t i=0;i<1;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b1_expected_argmax[i]>>(8*b)));
for (size_t i=0;i<10192;++i) h=feed(h,(uint8_t)p302_mlp_b13_input[i]);
for (size_t i=0;i<10192;++i) h=feed(h,(uint8_t)p302_mlp_b13_expected_input[i]);
for (size_t i=0;i<1300;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_fc1_raw[i]>>(8*b)));
for (size_t i=0;i<1300;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_fc1_biased[i]>>(8*b)));
for (size_t i=0;i<1300;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_fc1_rounded[i]>>(8*b)));
for (size_t i=0;i<1300;++i) h=feed(h,(uint8_t)p302_mlp_b13_expected_fc1_quant[i]);
for (size_t i=0;i<1300;++i) h=feed(h,(uint8_t)p302_mlp_b13_expected_fc1_relu[i]);
for (size_t i=0;i<1300;++i) h=feed(h,(uint8_t)p302_mlp_b13_expected_fc2_input[i]);
for (size_t i=0;i<130;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_fc2_raw[i]>>(8*b)));
for (size_t i=0;i<130;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_fc2_logits[i]>>(8*b)));
for (size_t i=0;i<13;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_mlp_b13_expected_argmax[i]>>(8*b)));
for (size_t i=0;i<784;++i) h=feed(h,(uint8_t)p302_cnn_b1_input[i]);
for (size_t i=0;i<784;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_input[i]);
for (size_t i=0;i<6084;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_im2col[i]);
for (size_t i=0;i<72;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_conv_weights_b[i]);
for (size_t i=0;i<5408;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_conv_raw[i]>>(8*b)));
for (size_t i=0;i<5408;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_conv_biased[i]>>(8*b)));
for (size_t i=0;i<5408;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_conv_rounded[i]>>(8*b)));
for (size_t i=0;i<5408;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_conv_quant[i]);
for (size_t i=0;i<5408;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_conv_relu[i]);
for (size_t i=0;i<1352;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_pool[i]);
for (size_t i=0;i<1352;++i) h=feed(h,(uint8_t)p302_cnn_b1_expected_flatten[i]);
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_fc_raw[i]>>(8*b)));
for (size_t i=0;i<10;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_fc_logits[i]>>(8*b)));
for (size_t i=0;i<1;++i) for (unsigned b=0;b<4;++b) h=feed(h,(uint8_t)((uint32_t)p302_cnn_b1_expected_argmax[i]>>(8*b)));
if (h != UINT32_C(2882304555)) return 1;
printf("%08" PRIx32 "\n",h); return 0; }
