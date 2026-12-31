lqv $v0[0], 0(a4) ; pixels 0 - 7
lqv $v1[0], 0(a5) ; the dither's part of the quads
lqv $v2[0], 160(t3) ; and of the four pixels in each
lqv $v3[0], 16(a4) ; 8 - 15
addiu a6, zero, 0xAA ; the odd
lqv $v4[0], 48(a4) ; 8 - 15
ctc2 a6, $1 ; VCC
vadd $v5, $v1, $v2[2] ; the dither
vmrg $v6, $v3, $v0[1q] ; 1 9 3 11 5 13 7 15
lqv $v9[0], 32(a4) ; pixels 0 - 7
vadd $v10, $v1, $v2[1] ; the dither
lqv $v11[0], 96(t3) ; the numbers
vadd $v12, $v1, $v2[0] ; the dither
lqv $v13[0], 96(t2) ; the upper left pixels: the light
addiu a6, zero, 0x55 ; the even elements
vadd $v1, $v1, $v2[3] ; the dither
vmrg $v14, $v4, $v9[1q] ; the row below
ctc2 a6, $1 ; VCC
vmudl $v15, $v6, $v11[7] ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $v16, $v6, $v11[2] ; blue
lqv $v17[0], 240(t2) ; the lower right: the light
lqv $v18[0], 208(t2) ; the lower right: the light
vmrg $v4, $v9, $v4[0q] ; the row below
vmudn $v9, $v14, $v11[2] ; blue
vmrg $v0, $v0, $v3[0q] ; pixels 0 8 2 10 4 12 6 14
vmudl $v3, $v14, $v11[7] ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $v6, $v6, $v11[1] ; green
vmudl $v19, $v4, $v11[7] ; red, 5 bits at bit 14 (what is below them does no harm)
lqv $v20[0], 160(t2) ; the lower left: the light
vmudn $v21, $v0, $v11[2] ; blue
lqv $v22[0], 128(t2) ; the upper right: the light
lqv $v23[0], 144(t2) ; the upper right: the light
vmudn $v14, $v14, $v11[1] ; green
lqv $v24[0], 112(t2) ; the upper right: the light
vmudn $v25, $v4, $v11[1] ; green
vmulf $v3, $v3, $v18 ; x the light
vand $v6, $v6, $v11[0] ; 
lqv $v18[0], 224(t2) ; the lower right: the light
lqv $v26[0], 64(t2) ; the upper left pixels: the light
vand $v14, $v14, $v11[0] ; 
vmudn $v4, $v4, $v11[2] ; blue
lqv $v27[0], 80(t2) ; the upper left pixels: the light
lqv $v28[0], 176(t2) ; the lower left: the light
vand $v25, $v25, $v11[0] ; 
vmudn $v29, $v0, $v11[1] ; green
vmudl $v0, $v0, $v11[7] ; red, 5 bits at bit 14 (what is below them does no harm)
vand $v4, $v4, $v11[0] ; 
vand $v16, $v16, $v11[0] ; 
vmulf $v14, $v14, $v18 ; x the light
vand $v18, $v21, $v11[0] ; 
vand $v21, $v29, $v11[0] ; 
lqv $v29[0], 192(t2) ; the lower left: the light
vand $v9, $v9, $v11[0] ; 
vmulf $v25, $v25, $v28 ; x the light
vmulf $v6, $v6, $v22 ; x the light
vmulf $v16, $v16, $v23 ; x the light
vmulf $v13, $v18, $v13 ; x the light
vmulf $v18, $v19, $v20 ; x the light
vmudh $v19, $v25, $v11[3] ; x 4, held at full
vmudh $v6, $v6, $v11[3] ; x 4, held at full
addiu a6, zero, 0x55 ; the even elements
vmulf $v4, $v4, $v29 ; x the light
vmulf $v9, $v9, $v17 ; x the light
ctc2 a6, $1 ; VCC
vmudh $v14, $v14, $v11[3] ; x 4, held at full
vmulf $v15, $v15, $v24 ; x the light
vadd $v6, $v6, $v10 ; 
vmulf $v0, $v0, $v26 ; x the light
vmulf $v17, $v21, $v27 ; x the light
vmudh $v9, $v9, $v11[3] ; x 4, held at full
addiu a6, zero, 0xAA ; the odd
vmudh $v3, $v3, $v11[3] ; x 4, held at full
vmudh $v4, $v4, $v11[3] ; x 4, held at full
vmudh $v17, $v17, $v11[3] ; x 4, held at full
vmudh $v0, $v0, $v11[3] ; x 4, held at full
vmudh $v13, $v13, $v11[3] ; x 4, held at full
vadd $v9, $v9, $v1 ; 
vmudh $v18, $v18, $v11[3] ; x 4, held at full
vmudh $v15, $v15, $v11[3] ; x 4, held at full
vadd $v0, $v0, $v12 ; 
vadd $v19, $v19, $v5 ; 
vadd $v4, $v4, $v5 ; 
vadd $v14, $v14, $v1 ; 
vmudh $v16, $v16, $v11[3] ; x 4, held at full
vadd $v15, $v15, $v10 ; 
vadd $v13, $v13, $v12 ; 
vand $v9, $v9, $v11[0] ; 
vand $v14, $v14, $v11[0] ; 
vadd $v5, $v18, $v5 ; 
vand $v18, $v19, $v11[0] ; 
vand $v13, $v13, $v11[0] ; 
vadd $v10, $v16, $v10 ; 
vand $v0, $v0, $v11[0] ; 
vadd $v1, $v3, $v1 ; 
vand $v3, $v5, $v11[0] ; 
vand $v5, $v15, $v11[0] ; 
vand $v6, $v6, $v11[0] ; 
vand $v1, $v1, $v11[0] ; 
vand $v4, $v4, $v11[0] ; 
vmudl $v14, $v14, $v11[5] ; green into its place
vmadl $v9, $v9, $v11[6] ; blue
vmadn $v1, $v1, $v11[4] ; red
vand $v9, $v10, $v11[0] ; 
vadd $v10, $v17, $v12 ; 
vmudl $v12, $v18, $v11[5] ; green into its place
vmadl $v4, $v4, $v11[6] ; blue
vmadn $v3, $v3, $v11[4] ; red
vand $v4, $v10, $v11[0] ; 
vmudl $v6, $v6, $v11[5] ; green into its place
vmadl $v6, $v9, $v11[6] ; blue
vmadn $v5, $v5, $v11[4] ; red
vmudl $v4, $v4, $v11[5] ; green into its place
vmadl $v4, $v13, $v11[6] ; blue
vmadn $v0, $v0, $v11[4] ; red
vmrg $v4, $v3, $v1[0q] ; 
vmrg $v6, $v0, $v5[0q] ; pixels 0 - 7
vor $v4, $v4, $v2[7] ; the lowest bit: a whole pixel
ctc2 a6, $1 ; VCC
vmrg $v0, $v5, $v0[1q] ; 8 - 15
vmrg $v1, $v1, $v3[1q] ; 
vor $v3, $v6, $v2[7] ; the lowest bit: a whole pixel
vor $v0, $v0, $v2[7] ; the lowest bit: a whole pixel
vor $v1, $v1, $v2[7] ; the lowest bit: a whole pixel
sqv $v4[0], 32(a4) ; 
sqv $v3[0], 0(a4) ; 
sqv $v0[0], 16(a4) ; 
sqv $v1[0], 48(a4) ; 
