vrsq $v0, $v0, $v13[0] ; 2^31 / the root of it @M
lqv $v14[0], 112(t2) ; the sum so far
vrsqh $v15, $v0, $v31[0] ; @M
lqv $v16[0], 64(t0) ; the upper right: the normal, y
vrsq $v0, $v1, $v13[1] ; 2^31 / the root of it
vrsqh $v15, $v1, $v31[1] ; 
vrsq $v0, $v2, $v13[2] ; 2^31 / the root of it
vrsqh $v15, $v2, $v31[2] ; 
vrsq $v0, $v3, $v13[3] ; 2^31 / the root of it
vrsqh $v15, $v3, $v31[3] ; 
vrsq $v0, $v4, $v13[4] ; 2^31 / the root of it
lqv $v17[0], 32(t2) ; the lower right: the normal, y
vrsqh $v15, $v4, $v31[4] ; 
lqv $v18[0], 48(t2) ; the lower right: the normal, z
vrsq $v0, $v5, $v13[5] ; 2^31 / the root of it
vrsqh $v15, $v5, $v31[5] ; 
vrsq $v0, $v6, $v13[6] ; 2^31 / the root of it
vrsqh $v15, $v6, $v31[6] ; 
lqv $v19[0], 80(t0) ; the upper right: the normal, z
lqv $v20[0], 16(t2) ; the lower right: the normal, x
vrsq $v0, $v7, $v13[7] ; 2^31 / the root of it
vrsqh $v15, $v7, $v31[7] ; 
vmudl $v0, $v0, $v7[1] ; 0.42 / the distance, 16 bits of fraction
vmadm $v0, $v15, $v7[1] ; 
vmadn $v15, $v31, $v31[0] ; 
vxor $v13, $v13, $v7[0] ; 1 - the distance squared
vmudm $v21, $v11, $v15 ; from the light, 0.42 long, y
vmadh $v11, $v11, $v0 ; 
vmudm $v21, $v10, $v15 ; from the light, 0.42 long, x
vmadh $v10, $v10, $v0 ; 
lqv $v21[0], 112(t0) ; the lower left: the normal, y
vmudm $v15, $v12, $v15 ; from the light, 0.42 long, z
vmadh $v0, $v12, $v0 ; 
vadd $v12, $v10, $v4 ; Blinn's half way between the light's way and the eye's, x
vadd $v15, $v11, $v5 ; Blinn's half way between the light's way and the eye's, y
vadd $v22, $v0, $v6 ; Blinn's half way between the light's way and the eye's, z
vmulf $v13, $v13, $v13 ; squared: the fall-off
vmulf $v23, $v12, $v12 ; its length squared
vmacf $v23, $v15, $v15 ; 
vmacf $v23, $v22, $v22 ; 
lqv $v24[0], 96(t0) ; the lower left: the normal, x
vmulf $v25, $v20, $v10 ; normal . light
vmacf $v25, $v17, $v11 ; 
vmacu $v25, $v18, $v0 ; 0 or more
vrsq $v26, $v0, $v23[0] ; 2^31 / the root of it @M
vrsqh $v27, $v0, $v31[0] ; @M
vrsq $v26, $v1, $v23[1] ; 2^31 / the root of it
vrsqh $v27, $v1, $v31[1] ; 
lqv $v28[0], 48(t0) ; the upper right: the normal, x
vrsq $v26, $v2, $v23[2] ; 2^31 / the root of it
vrsqh $v27, $v2, $v31[2] ; 
vrsq $v26, $v3, $v23[3] ; 2^31 / the root of it
vrsqh $v27, $v3, $v31[3] ; 
vrsq $v26, $v4, $v23[4] ; 2^31 / the root of it
vrsqh $v27, $v4, $v31[4] ; 
vrsq $v26, $v5, $v23[5] ; 2^31 / the root of it
vrsqh $v27, $v5, $v31[5] ; 
vrsq $v26, $v6, $v23[6] ; 2^31 / the root of it
vrsqh $v27, $v6, $v31[6] ; 
vrsq $v26, $v7, $v23[7] ; 2^31 / the root of it
vrsqh $v27, $v7, $v31[7] ; 
vmudl $v23, $v26, $v7[2] ; 0.97 / its length
vmadm $v23, $v27, $v7[2] ; 
vmadn $v26, $v31, $v31[0] ; 
vmulf $v27, $v28, $v10 ; normal . light
vmacf $v27, $v16, $v11 ; 
vmacu $v27, $v19, $v0 ; 0 or more
vmudm $v29, $v15, $v26 ; 0.97 long, y
vmadh $v15, $v15, $v23 ; 
vmudm $v29, $v22, $v26 ; 0.97 long, z
vmadh $v22, $v22, $v23 ; 
lqv $v29[0], 0(t2) ; the lower left: the normal, z
vmudm $v26, $v12, $v26 ; 0.97 long, x
vmadh $v12, $v12, $v23 ; 
vmulf $v23, $v24, $v10 ; normal . light
vmacf $v23, $v21, $v11 ; 
vmacu $v23, $v29, $v0 ; 0 or more
lqv $v26[0], 16(t0) ; the upper left pixels: the normal, y
vmulf $v24, $v24, $v12 ; normal . half way
vmacf $v21, $v21, $v15 ; 
lqv $v21[0], 0(t0) ; the upper left pixels: the normal, x
vmacf $v24, $v29, $v22 ; 
vmacu $v24, $v8, $v7[4] ; less the highlight's edge, 0 or more
lqv $v29[0], 32(t0) ; the upper left pixels: the normal, z
vmulf $v28, $v28, $v12 ; normal . half way
vmacf $v16, $v16, $v15 ; 
vmacf $v16, $v19, $v22 ; 
vmacu $v16, $v8, $v7[4] ; less the highlight's edge, 0 or more
vmulf $v19, $v21, $v12 ; normal . half way
lqv $v19[0], 144(t2) ; the sum so far
vmacf $v28, $v26, $v15 ; 
vmacf $v28, $v29, $v22 ; 
vmacu $v28, $v8, $v7[4] ; less the highlight's edge, 0 or more
vmulf $v12, $v20, $v12 ; normal . half way
vmacf $v12, $v17, $v15 ; 
lqv $v12[0], 176(t2) ; the sum so far
vmacf $v15, $v18, $v22 ; 
vmacu $v15, $v8, $v7[4] ; less the highlight's edge, 0 or more
vmudh $v17, $v28, $v7[3] ; 1 in the middle
vmudh $v16, $v16, $v7[3] ; 1 in the middle
lqv $v18[0], 192(t2) ; the sum so far
vmulf $v20, $v13, $v9[7] ; the shine's
lqv $v22[0], 64(t2) ; the sum so far
vmudh $v15, $v15, $v7[3] ; 1 in the middle
vmudh $v24, $v24, $v7[3] ; 1 in the middle
vmulf $v17, $v17, $v17 ; squared
vmulf $v16, $v16, $v16 ; squared
vmulf $v10, $v21, $v10 ; normal . light
vmacf $v10, $v26, $v11 ; 
vmacu $v0, $v29, $v0 ; 0 or more
vmulf $v10, $v24, $v24 ; squared
vmulf $v11, $v15, $v15 ; squared
lqv $v15[0], 128(t2) ; the sum so far
vmulf $v17, $v17, $v17 ; and again
lqv $v21[0], 208(t2) ; the sum so far
vmulf $v16, $v16, $v16 ; and again
vmulf $v10, $v10, $v10 ; and again
vmulf $v11, $v11, $v11 ; and again
vmulf $v24, $v27, $v13 ; x the fall-off
vmacf $v16, $v16, $v20 ; + the highlight x its
vmulf $v0, $v0, $v13 ; x the fall-off
vmacf $v0, $v17, $v20 ; + the highlight x its
lqv $v17[0], 160(t2) ; the sum so far
vmulf $v23, $v23, $v13 ; x the fall-off
vmacf $v10, $v10, $v20 ; + the highlight x its
vmulf $v23, $v16, $v9[4] ; x the light's red
vmulf $v13, $v25, $v13 ; x the fall-off
lqv $v13[0], 96(t2) ; the sum so far
vmacf $v11, $v11, $v20 ; + the highlight x its
vmulf $v20, $v0, $v9[4] ; x the light's red
vmulf $v24, $v16, $v9[5] ; x the light's green
vmulf $v25, $v0, $v9[6] ; x the light's blue
vmulf $v0, $v0, $v9[5] ; x the light's green
lqv $v26[0], 224(t2) ; the sum so far
vmulf $v27, $v10, $v9[4] ; x the light's red
vadd $v14, $v14, $v23 ; added
vadd $v20, $v22, $v20 ; added
vmulf $v22, $v10, $v9[5] ; x the light's green
vadd $v15, $v15, $v24 ; added
lqv $v23[0], 240(t2) ; the sum so far
vadd $v13, $v13, $v25 ; added
lqv $v24[0], 80(t2) ; the sum so far
vmulf $v10, $v10, $v9[6] ; x the light's blue
vmulf $v16, $v16, $v9[6] ; x the light's blue
vadd $v12, $v12, $v22 ; added
vmulf $v22, $v11, $v9[5] ; x the light's green
sqv $v14[0], 112(t2) ; 
vadd $v14, $v17, $v27 ; added
vmulf $v17, $v11, $v9[4] ; x the light's red
vmulf $v9, $v11, $v9[6] ; x the light's blue
sqv $v20[0], 64(t2) ; 
vadd $v0, $v24, $v0 ; added
sqv $v13[0], 96(t2) ; 
sqv $v14[0], 160(t2) ; 
vadd $v11, $v26, $v22 ; added
sqv $v15[0], 128(t2) ; 
vadd $v10, $v18, $v10 ; added
sqv $v12[0], 176(t2) ; 
vadd $v9, $v23, $v9 ; added
sqv $v0[0], 80(t2) ; 
vadd $v0, $v19, $v16 ; added
vadd $v12, $v21, $v17 ; added
sqv $v11[0], 224(t2) ; 
sqv $v10[0], 192(t2) ; 
sqv $v9[0], 240(t2) ; 
sqv $v0[0], 144(t2) ; 
sqv $v12[0], 208(t2) ; 
