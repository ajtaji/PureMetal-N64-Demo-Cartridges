lqv $v5[0], 144(t3) ; the light everywhere
llv $v1[0], 96(t0) ; the lower left: pixel 8 @R:raw @M
addiu a6, zero, 0x55 ; the even elements
lqv $v4[0], 0(t3) ; the columns' part of the way, x
ctc2 a6, $1 ; VCC
lqv $v2[0], 64(t3) ; the depth's numbers
vadd $v3, $v31, $v5[5] ; the sums begin with it, green
llv $v6[0], 36(t0) ; the upper right: pixel 9 @R:raw @M
llv $v0[0], 4(t0) ; the upper right: pixel 1 @R:raw @M
llv $v9[0], 68(t0) ; the lower right: pixel 1 @R:raw @M
llv $v1[4], 104(t0) ; the lower left: pixel 10 @R:raw
lqv $v10[0], 16(t1) ; 8 - 15
lqv $v11[0], 0(t1) ; the upper row's Z words, pixels 0 - 7
llv $v12[0], 64(t0) ; the lower left: pixel 0 @R:raw @M
llv $v13[0], 100(t0) ; the lower right: pixel 9 @R:raw @M
lqv $v14[0], 32(t3) ; the columns' part of the way, z
llv $v9[4], 76(t0) ; the lower right: pixel 3 @R:raw
vmrg $v10, $v11, $v10[0q] ; the Z words of the upper left pixels, the same order
llv $v9[8], 84(t0) ; the lower right: pixel 5 @R:raw
vadd $v4, $v4, $v30[0] ; the way through each upper left pixel, x
llv $v6[4], 44(t0) ; the upper right: pixel 11 @R:raw
vadd $v11, $v31, $v5[4] ; the sums begin with it, red
llv $v13[4], 108(t0) ; the lower right: pixel 11 @R:raw
llv $v13[8], 116(t0) ; the lower right: pixel 13 @R:raw
vand $v15, $v10, $v2[0] ; the mantissa x 4
lqv $v16[0], 80(t3) ; the polynomial's and the masks
llv $v9[12], 92(t0) ; the lower right: pixel 7 @R:raw
llv $v0[4], 12(t0) ; the upper right: pixel 3 @R:raw
llv $v0[8], 20(t0) ; the upper right: pixel 5 @R:raw
vadd $v14, $v14, $v30[2] ; the way through each upper left pixel, z
vsub $v15, $v15, $v2[1] ; less 16384
llv $v6[8], 52(t0) ; the upper right: pixel 13 @R:raw
llv $v13[12], 124(t0) ; the lower right: pixel 15 @R:raw
llv $v0[12], 28(t0) ; the upper right: pixel 7 @R:raw
vadd $v17, $v31, $v5[6] ; the sums begin with it, blue
llv $v6[12], 60(t0) ; the upper right: pixel 15 @R:raw
llv $v1[8], 112(t0) ; the lower left: pixel 12 @R:raw
llv $v12[4], 72(t0) ; the lower left: pixel 2 @R:raw
vmrg $v5, $v9, $v13[0q] ; red and green, pixels 0 8 2 10 4 12 6 14 of the lower right
vmudn $v18, $v10, $v16[5] ; the next bit up
llv $v19[0], 32(t0) ; the upper left pixels: pixel 8 @R:raw @M
vmrg $v20, $v0, $v6[0q] ; red and green, pixels 0 8 2 10 4 12 6 14 of the upper right
llv $v12[8], 80(t0) ; the lower left: pixel 4 @R:raw
vmudn $v21, $v5, $v16[4] ; green up into the high byte
llv $v12[12], 88(t0) ; the lower left: pixel 6 @R:raw
llv $v1[12], 120(t0) ; the lower left: pixel 14 @R:raw
vmudh $v15, $v15, $v2[2] ; x -2: 32768 at the near plane
llv $v22[0], 0(t0) ; the upper left pixels: pixel 0 @R:raw @M
llv $v19[4], 40(t0) ; the upper left pixels: pixel 10 @R:raw
vmudn $v23, $v18, $v16[5] ; the last one
llv $v19[8], 48(t0) ; the upper left pixels: pixel 12 @R:raw
vmudn $v24, $v20, $v16[4] ; green up into the high byte
llv $v22[4], 8(t0) ; the upper left pixels: pixel 2 @R:raw
vmrg $v25, $v12, $v1[0q] ; red and green, pixels 0 8 2 10 4 12 6 14 of the lower left
llv $v19[12], 56(t0) ; the upper left pixels: pixel 14 @R:raw
vmudm $v26, $v15, $v2[3] ; a 16th
vxor $v21, $v21, $v16[3] ; y
llv $v22[8], 16(t0) ; the upper left pixels: pixel 4 @R:raw
vxor $v27, $v5, $v16[3] ; x: 128 is 0, and turned round
llv $v22[12], 24(t0) ; the upper left pixels: pixel 6 @R:raw
addiu a6, zero, 0xAA ; the odd elements
vmudn $v5, $v25, $v16[4] ; green up into the high byte
vxor $v20, $v20, $v16[3] ; x: 128 is 0, and turned round
vxor $v24, $v24, $v16[3] ; y
vmrg $v28, $v22, $v19[0q] ; red and green, pixels 0 8 2 10 4 12 6 14 of the upper left pixels
vlt $v10, $v10, $v31 ; bit 15 of the exponent
vxor $v10, $v25, $v16[3] ; x: 128 is 0, and turned round
sqv $v3[0], 176(t2) ; 
vmrg $v15, $v26, $v15 ; 
ctc2 a6, $1 ; VCC
vmudn $v25, $v28, $v16[4] ; green up into the high byte
sqv $v11[0], 160(t2) ; 
vmrg $v6, $v6, $v0[1q] ; blue and alpha
vxor $v0, $v28, $v16[3] ; x: 128 is 0, and turned round
vmrg $v1, $v1, $v12[1q] ; blue and alpha
vmrg $v12, $v19, $v22[1q] ; blue and alpha
vxor $v19, $v25, $v16[3] ; y
vmudm $v22, $v15, $v2[4] ; a quarter
vmrg $v9, $v13, $v9[1q] ; blue and alpha
vlt $v13, $v18, $v31 ; 
vxor $v12, $v12, $v16[3] ; z
vmrg $v13, $v22, $v15 ; 
lqv $v15[0], 16(t3) ; the columns' part of the way, y
vmulf $v18, $v0, $v0 ; the length squared ...
vmacf $v18, $v19, $v19 ; 
vmacf $v18, $v12, $v12 ; ... 1 to 2 times 0.4835
vmudm $v22, $v13, $v2[5] ; a half
vxor $v6, $v6, $v16[3] ; z
sqv $v11[0], 112(t2) ; 
vxor $v5, $v5, $v16[3] ; y
vlt $v23, $v23, $v31 ; 
vmrg $v13, $v22, $v13 ; 32768 x (far - depth)
vmulf $v22, $v20, $v20 ; the length squared ...
vmacf $v22, $v24, $v24 ; 
vmacf $v22, $v6, $v6 ; ... 1 to 2 times 0.4835
vmulf $v23, $v18, $v16[2] ; 1 / the length, by a parabola
vmudm $v13, $v13, $v2[6] ; x (far - near) / far
sqv $v17[0], 144(t2) ; 
vadd $v15, $v15, $v30[1] ; the way through each upper left pixel, y
sqv $v17[0], 240(t2) ; 
vmulf $v25, $v22, $v16[2] ; 1 / the length, by a parabola
vadd $v23, $v23, $v16[1] ; 
vadd $v2, $v13, $v2[7] ; + near / far: 32768 x near / w
sqv $v11[0], 208(t2) ; 
vxor $v1, $v1, $v16[3] ; z
vxor $v9, $v9, $v16[3] ; z
vmulf $v13, $v10, $v10 ; the length squared ...
sqv $v11[0], 64(t2) ; 
vmacf $v11, $v5, $v5 ; 
vmacf $v11, $v1, $v1 ; ... 1 to 2 times 0.4835
vadd $v13, $v25, $v16[1] ; 
vrcp $v25, $v0, $v2[0] ; 2^31 / it @M
vmulf $v18, $v23, $v18 ; 
vmulf $v23, $v11, $v16[2] ; 1 / the length, by a parabola
vmulf $v26, $v4, $v4 ; the way's length squared
vmacf $v26, $v15, $v15 ; 
vmacf $v26, $v14, $v14 ; 
sqv $v3[0], 224(t2) ; 
vadd $v18, $v18, $v16[0] ; 
vrcph $v28, $v0, $v31[0] ; @M
vadd $v23, $v23, $v16[1] ; 
vmulf $v29, $v27, $v27 ; the length squared ...
vmacf $v29, $v21, $v21 ; 
vmacf $v29, $v9, $v9 ; ... 1 to 2 times 0.4835
vmulf $v0, $v0, $v18 ; x, 0.42 long
vrcp $v25, $v1, $v2[1] ; 2^31 / it
vmulf $v19, $v19, $v18 ; y, 0.42 long
vrcph $v28, $v1, $v31[1] ; 
vmulf $v13, $v13, $v22 ; 
vrcp $v25, $v2, $v2[2] ; 2^31 / it
vmulf $v11, $v23, $v11 ; 
sqv $v0[0], 0(t0) ; the upper left pixels, x @W:raw
vrcph $v28, $v2, $v31[2] ; 
sqv $v3[0], 80(t2) ; 
vrcp $v25, $v3, $v2[3] ; 2^31 / it
vrcph $v28, $v3, $v31[3] ; 
vadd $v0, $v13, $v16[0] ; 
vmulf $v12, $v12, $v18 ; z, 0.42 long
vmulf $v13, $v26, $v16[2] ; 1 / the length
vrcp $v25, $v4, $v2[4] ; 2^31 / it
vrcph $v28, $v4, $v31[4] ; 
vmulf $v18, $v29, $v16[2] ; 1 / the length, by a parabola
vrcp $v25, $v5, $v2[5] ; 2^31 / it
vadd $v13, $v13, $v16[1] ; 
vmulf $v20, $v20, $v0 ; x, 0.42 long
vadd $v18, $v18, $v16[1] ; 
vadd $v11, $v11, $v16[0] ; 
sqv $v19[0], 16(t0) ; the upper left pixels, y @W:raw
vrcph $v28, $v5, $v31[5] ; 
vrcp $v25, $v6, $v2[6] ; 2^31 / it
vmulf $v18, $v18, $v29 ; 
vrcph $v28, $v6, $v31[6] ; 
vmulf $v13, $v13, $v26 ; 
vmulf $v10, $v10, $v11 ; x, 0.42 long
vrcp $v25, $v7, $v2[7] ; 2^31 / it
vrcph $v28, $v7, $v31[7] ; 
vmulf $v2, $v24, $v0 ; y, 0.42 long
sqv $v12[0], 32(t0) ; the upper left pixels, z @W:raw
vmulf $v6, $v6, $v0 ; z, 0.42 long
vmulf $v1, $v1, $v11 ; z, 0.42 long
vadd $v0, $v18, $v16[0] ; 
sqv $v17[0], 96(t2) ; 
sqv $v20[0], 48(t0) ; the upper right, x @W:raw
vmudl $v12, $v25, $v16[6] ; w in 1473rds
vmadn $v12, $v28, $v16[6] ; 
vadd $v13, $v13, $v16[0] ; 
sqv $v2[0], 64(t0) ; the upper right, y @W:raw
vmulf $v2, $v21, $v0 ; y, 0.42 long
sqv $v6[0], 80(t0) ; the upper right, z @W:raw
sqv $v10[0], 96(t0) ; the lower left, x @W:raw
vmulf $v6, $v5, $v11 ; y, 0.42 long
vmulf $v9, $v9, $v0 ; z, 0.42 long
sqv $v3[0], 128(t2) ; 
vmulf $v5, $v15, $v13 ; the way 0.42 long, y
sqv $v1[0], 0(t2) ; the lower left, z
sqv $v2[0], 32(t2) ; the lower right, y
vmulf $v3, $v27, $v0 ; x, 0.42 long
vmudm $v1, $v4, $v12 ; the place from the eye, 512ths, x
vmulf $v4, $v4, $v13 ; the way 0.42 long, x
sqv $v17[0], 192(t2) ; 
vmudm $v2, $v15, $v12 ; the place from the eye, 512ths, y
sqv $v9[0], 48(t2) ; the lower right, z
sqv $v3[0], 16(t2) ; the lower right, x
vmudm $v3, $v14, $v12 ; the place from the eye, 512ths, z
sqv $v6[0], 112(t0) ; the lower left, y @W:raw
vmulf $v6, $v14, $v13 ; the way 0.42 long, z
