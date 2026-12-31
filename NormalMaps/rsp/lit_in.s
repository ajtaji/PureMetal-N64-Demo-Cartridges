# lit: one light added to the 32 pixels of the group (vsched.py)
# IN: what reach left, $v4 - $v6 the way 0.42 long, $v7 the light's numbers, $v8 all 0x4000, t0 / t2 the normals and the sums
#! vpool 0 9-29
#! pin $ux $v4
#! pin $uy $v5
#! pin $uz $v6
#! pin $l $v9
#! pin $ex $v10
#! pin $ey $v11
#! pin $ez $v12
#! pin $d $v13
#! pin $k $v7
#! pin $one $v8
#! pin $zero $v31
#! in $ux $uy $uz $l $ex $ey $ez $d $k $one $zero
vrsq $rl, $v0, $d[0]                         ; 2^31 / the root of it @M
vrsqh $rh, $v0, $zero[0]                     ; @M
vrsq $rl, $v1, $d[1]                         ; 2^31 / the root of it
vrsqh $rh, $v1, $zero[1]                     ; 
vrsq $rl, $v2, $d[2]                         ; 2^31 / the root of it
vrsqh $rh, $v2, $zero[2]                     ; 
vrsq $rl, $v3, $d[3]                         ; 2^31 / the root of it
vrsqh $rh, $v3, $zero[3]                     ; 
vrsq $rl, $v4, $d[4]                         ; 2^31 / the root of it
vrsqh $rh, $v4, $zero[4]                     ; 
vrsq $rl, $v5, $d[5]                         ; 2^31 / the root of it
vrsqh $rh, $v5, $zero[5]                     ; 
vrsq $rl, $v6, $d[6]                         ; 2^31 / the root of it
vrsqh $rh, $v6, $zero[6]                     ; 
vrsq $rl, $v7, $d[7]                         ; 2^31 / the root of it
vrsqh $rh, $v7, $zero[7]                     ; 
vmudl $j, $rl, $k[1]                         ; 0.42 / the distance, 16 bits of fraction
vmadm $gh, $rh, $k[1]                        ; 
vmadn $gl, $zero, $zero[0]                   ; 
vmudm $j, $ex, $gl                           ; from the light, 0.42 long, x
vmadh $ex2, $ex, $gh                         ; 
vmudm $j, $ey, $gl                           ; from the light, 0.42 long, y
vmadh $ey2, $ey, $gh                         ; 
vmudm $j, $ez, $gl                           ; from the light, 0.42 long, z
vmadh $ez2, $ez, $gh                         ; 
vadd $hx, $ex2, $ux                          ; Blinn's half way between the light's way and the eye's, x
vadd $hy, $ey2, $uy                          ; Blinn's half way between the light's way and the eye's, y
vadd $hz, $ez2, $uz                          ; Blinn's half way between the light's way and the eye's, z
vmulf $d2, $hx, $hx                          ; its length squared
vmacf $d2, $hy, $hy                          ; 
vmacf $d2, $hz, $hz                          ; 
vrsq $sl, $v0, $d2[0]                        ; 2^31 / the root of it @M
vrsqh $sh, $v0, $zero[0]                     ; @M
vrsq $sl, $v1, $d2[1]                        ; 2^31 / the root of it
vrsqh $sh, $v1, $zero[1]                     ; 
vrsq $sl, $v2, $d2[2]                        ; 2^31 / the root of it
vrsqh $sh, $v2, $zero[2]                     ; 
vrsq $sl, $v3, $d2[3]                        ; 2^31 / the root of it
vrsqh $sh, $v3, $zero[3]                     ; 
vrsq $sl, $v4, $d2[4]                        ; 2^31 / the root of it
vrsqh $sh, $v4, $zero[4]                     ; 
vrsq $sl, $v5, $d2[5]                        ; 2^31 / the root of it
vrsqh $sh, $v5, $zero[5]                     ; 
vrsq $sl, $v6, $d2[6]                        ; 2^31 / the root of it
vrsqh $sh, $v6, $zero[6]                     ; 
vrsq $sl, $v7, $d2[7]                        ; 2^31 / the root of it
vrsqh $sh, $v7, $zero[7]                     ; 
vmudl $j, $sl, $k[2]                         ; 0.97 / its length
vmadm $ih, $sh, $k[2]                        ; 
vmadn $il, $zero, $zero[0]                   ; 
vmudm $j, $hx, $il                           ; 0.97 long, x
vmadh $hx2, $hx, $ih                         ; 
vmudm $j, $hy, $il                           ; 0.97 long, y
vmadh $hy2, $hy, $ih                         ; 
vmudm $j, $hz, $il                           ; 0.97 long, z
vmadh $hz2, $hz, $ih                         ; 
vxor $f1, $d, $k[0]                          ; 1 - the distance squared
vmulf $f, $f1, $f1                           ; squared: the fall-off
vmulf $fs, $f, $l[7]                         ; the shine's
lqv $mxtl[0], 0(t0)                          ; the upper left pixels: the normal, x
lqv $mytl[0], 16(t0)                         ; the upper left pixels: the normal, y
lqv $mztl[0], 32(t0)                         ; the upper left pixels: the normal, z
lqv $s0tl[0], 64(t2)                         ; the sum so far
lqv $s1tl[0], 80(t2)                         ; the sum so far
lqv $s2tl[0], 96(t2)                         ; the sum so far
vmulf $atl, $mxtl, $ex2                      ; normal . light
vmacf $atl, $mytl, $ey2                      ; 
vmacu $atl, $mztl, $ez2                      ; 0 or more
vmulf $btl, $mxtl, $hx2                      ; normal . half way
vmacf $btl, $mytl, $hy2                      ; 
vmacf $btl, $mztl, $hz2                      ; 
vmacu $btl, $one, $k[4]                      ; less the highlight's edge, 0 or more
vmudh $b1tl, $btl, $k[3]                     ; 1 in the middle
vmulf $b2tl, $b1tl, $b1tl                    ; squared
vmulf $b3tl, $b2tl, $b2tl                    ; and again
vmulf $itl, $atl, $f                         ; x the fall-off
vmacf $itl, $b3tl, $fs                       ; + the highlight x its
vmulf $c0tl, $itl, $l[4]                     ; x the light's red
vmulf $c1tl, $itl, $l[5]                     ; x the light's green
vmulf $c2tl, $itl, $l[6]                     ; x the light's blue
vadd $s0tl2, $s0tl, $c0tl                    ; added
vadd $s1tl2, $s1tl, $c1tl                    ; added
vadd $s2tl2, $s2tl, $c2tl                    ; added
sqv $s0tl2[0], 64(t2)                        ; 
sqv $s1tl2[0], 80(t2)                        ; 
sqv $s2tl2[0], 96(t2)                        ; 
lqv $mxtr[0], 48(t0)                         ; the upper right: the normal, x
lqv $mytr[0], 64(t0)                         ; the upper right: the normal, y
lqv $mztr[0], 80(t0)                         ; the upper right: the normal, z
lqv $s0tr[0], 112(t2)                        ; the sum so far
lqv $s1tr[0], 128(t2)                        ; the sum so far
lqv $s2tr[0], 144(t2)                        ; the sum so far
vmulf $atr, $mxtr, $ex2                      ; normal . light
vmacf $atr, $mytr, $ey2                      ; 
vmacu $atr, $mztr, $ez2                      ; 0 or more
vmulf $btr, $mxtr, $hx2                      ; normal . half way
vmacf $btr, $mytr, $hy2                      ; 
vmacf $btr, $mztr, $hz2                      ; 
vmacu $btr, $one, $k[4]                      ; less the highlight's edge, 0 or more
vmudh $b1tr, $btr, $k[3]                     ; 1 in the middle
vmulf $b2tr, $b1tr, $b1tr                    ; squared
vmulf $b3tr, $b2tr, $b2tr                    ; and again
vmulf $itr, $atr, $f                         ; x the fall-off
vmacf $itr, $b3tr, $fs                       ; + the highlight x its
vmulf $c0tr, $itr, $l[4]                     ; x the light's red
vmulf $c1tr, $itr, $l[5]                     ; x the light's green
vmulf $c2tr, $itr, $l[6]                     ; x the light's blue
vadd $s0tr2, $s0tr, $c0tr                    ; added
vadd $s1tr2, $s1tr, $c1tr                    ; added
vadd $s2tr2, $s2tr, $c2tr                    ; added
sqv $s0tr2[0], 112(t2)                       ; 
sqv $s1tr2[0], 128(t2)                       ; 
sqv $s2tr2[0], 144(t2)                       ; 
lqv $mxbl[0], 96(t0)                         ; the lower left: the normal, x
lqv $mybl[0], 112(t0)                        ; the lower left: the normal, y
lqv $mzbl[0], 0(t2)                          ; the lower left: the normal, z
lqv $s0bl[0], 160(t2)                        ; the sum so far
lqv $s1bl[0], 176(t2)                        ; the sum so far
lqv $s2bl[0], 192(t2)                        ; the sum so far
vmulf $abl, $mxbl, $ex2                      ; normal . light
vmacf $abl, $mybl, $ey2                      ; 
vmacu $abl, $mzbl, $ez2                      ; 0 or more
vmulf $bbl, $mxbl, $hx2                      ; normal . half way
vmacf $bbl, $mybl, $hy2                      ; 
vmacf $bbl, $mzbl, $hz2                      ; 
vmacu $bbl, $one, $k[4]                      ; less the highlight's edge, 0 or more
vmudh $b1bl, $bbl, $k[3]                     ; 1 in the middle
vmulf $b2bl, $b1bl, $b1bl                    ; squared
vmulf $b3bl, $b2bl, $b2bl                    ; and again
vmulf $ibl, $abl, $f                         ; x the fall-off
vmacf $ibl, $b3bl, $fs                       ; + the highlight x its
vmulf $c0bl, $ibl, $l[4]                     ; x the light's red
vmulf $c1bl, $ibl, $l[5]                     ; x the light's green
vmulf $c2bl, $ibl, $l[6]                     ; x the light's blue
vadd $s0bl2, $s0bl, $c0bl                    ; added
vadd $s1bl2, $s1bl, $c1bl                    ; added
vadd $s2bl2, $s2bl, $c2bl                    ; added
sqv $s0bl2[0], 160(t2)                       ; 
sqv $s1bl2[0], 176(t2)                       ; 
sqv $s2bl2[0], 192(t2)                       ; 
lqv $mxbr[0], 16(t2)                         ; the lower right: the normal, x
lqv $mybr[0], 32(t2)                         ; the lower right: the normal, y
lqv $mzbr[0], 48(t2)                         ; the lower right: the normal, z
lqv $s0br[0], 208(t2)                        ; the sum so far
lqv $s1br[0], 224(t2)                        ; the sum so far
lqv $s2br[0], 240(t2)                        ; the sum so far
vmulf $abr, $mxbr, $ex2                      ; normal . light
vmacf $abr, $mybr, $ey2                      ; 
vmacu $abr, $mzbr, $ez2                      ; 0 or more
vmulf $bbr, $mxbr, $hx2                      ; normal . half way
vmacf $bbr, $mybr, $hy2                      ; 
vmacf $bbr, $mzbr, $hz2                      ; 
vmacu $bbr, $one, $k[4]                      ; less the highlight's edge, 0 or more
vmudh $b1br, $bbr, $k[3]                     ; 1 in the middle
vmulf $b2br, $b1br, $b1br                    ; squared
vmulf $b3br, $b2br, $b2br                    ; and again
vmulf $ibr, $abr, $f                         ; x the fall-off
vmacf $ibr, $b3br, $fs                       ; + the highlight x its
vmulf $c0br, $ibr, $l[4]                     ; x the light's red
vmulf $c1br, $ibr, $l[5]                     ; x the light's green
vmulf $c2br, $ibr, $l[6]                     ; x the light's blue
vadd $s0br2, $s0br, $c0br                    ; added
vadd $s1br2, $s1br, $c1br                    ; added
vadd $s2br2, $s2br, $c2br                    ; added
sqv $s0br2[0], 208(t2)                       ; 
sqv $s1br2[0], 224(t2)                       ; 
sqv $s2br2[0], 240(t2)                       ; 
