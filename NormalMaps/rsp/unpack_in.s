# unpack: 16 x 2 pixels made ready for the lights, for tools/rsp_sched/vsched.py (named values, in dependency order).
# IN: t0 the group's normals (two rows of 16 RGBA pixels), t1 its row of Z words, t2 the scratch behind the sets (64 bytes for the
# normals that do not fit back, 192 the sums), t3 the command's numbers, $v30 the way at the group's first pixel (elements 0 - 2).
# OUT: the normals, turned round and 0.42 long, at t0 (8 vectors) and t2 (4); the sums at t2 + 64 begun with the light that is
# everywhere; $v1 - $v3 the places from the eye, $v4 - $v6 the way to them 0.42 long.
#! vpool 0-6 9-29
#! spool a6 a7
#! pin $px $v1
#! pin $py $v2
#! pin $pz $v3
#! pin $ux $v4
#! pin $uy $v5
#! pin $uz $v6
#! pin $zero $v31
#! pin $way $v30
#! in $zero $way
#! out $px $py $pz $ux $uy $uz
lqv $kd[0], 64(t3)                           ; the depth's numbers
lqv $kp[0], 80(t3)                           ; the polynomial's and the masks
lqv $z0[0], 0(t1)                            ; the upper row's Z words, pixels 0 - 7
lqv $z1[0], 16(t1)                           ; 8 - 15
llv $atl[0], 0(t0)                           ; the upper left pixels: pixel 0 @R:raw @M
llv $atl[4], 8(t0)                           ; the upper left pixels: pixel 2 @R:raw
llv $atl[8], 16(t0)                          ; the upper left pixels: pixel 4 @R:raw
llv $atl[12], 24(t0)                         ; the upper left pixels: pixel 6 @R:raw
llv $btl[0], 32(t0)                          ; the upper left pixels: pixel 8 @R:raw @M
llv $btl[4], 40(t0)                          ; the upper left pixels: pixel 10 @R:raw
llv $btl[8], 48(t0)                          ; the upper left pixels: pixel 12 @R:raw
llv $btl[12], 56(t0)                         ; the upper left pixels: pixel 14 @R:raw
llv $atr[0], 4(t0)                           ; the upper right: pixel 1 @R:raw @M
llv $atr[4], 12(t0)                          ; the upper right: pixel 3 @R:raw
llv $atr[8], 20(t0)                          ; the upper right: pixel 5 @R:raw
llv $atr[12], 28(t0)                         ; the upper right: pixel 7 @R:raw
llv $btr[0], 36(t0)                          ; the upper right: pixel 9 @R:raw @M
llv $btr[4], 44(t0)                          ; the upper right: pixel 11 @R:raw
llv $btr[8], 52(t0)                          ; the upper right: pixel 13 @R:raw
llv $btr[12], 60(t0)                         ; the upper right: pixel 15 @R:raw
llv $abl[0], 64(t0)                          ; the lower left: pixel 0 @R:raw @M
llv $abl[4], 72(t0)                          ; the lower left: pixel 2 @R:raw
llv $abl[8], 80(t0)                          ; the lower left: pixel 4 @R:raw
llv $abl[12], 88(t0)                         ; the lower left: pixel 6 @R:raw
llv $bbl[0], 96(t0)                          ; the lower left: pixel 8 @R:raw @M
llv $bbl[4], 104(t0)                         ; the lower left: pixel 10 @R:raw
llv $bbl[8], 112(t0)                         ; the lower left: pixel 12 @R:raw
llv $bbl[12], 120(t0)                        ; the lower left: pixel 14 @R:raw
llv $abr[0], 68(t0)                          ; the lower right: pixel 1 @R:raw @M
llv $abr[4], 76(t0)                          ; the lower right: pixel 3 @R:raw
llv $abr[8], 84(t0)                          ; the lower right: pixel 5 @R:raw
llv $abr[12], 92(t0)                         ; the lower right: pixel 7 @R:raw
llv $bbr[0], 100(t0)                         ; the lower right: pixel 9 @R:raw @M
llv $bbr[4], 108(t0)                         ; the lower right: pixel 11 @R:raw
llv $bbr[8], 116(t0)                         ; the lower right: pixel 13 @R:raw
llv $bbr[12], 124(t0)                        ; the lower right: pixel 15 @R:raw
addiu %e, zero, 0x55                         ; the even elements
ctc2 %e, $1                                  ; VCC
vmrg $rgtl, $atl, $btl[0q]                   ; red and green, pixels 0 8 2 10 4 12 6 14 of the upper left pixels
vmrg $rgtr, $atr, $btr[0q]                   ; red and green, pixels 0 8 2 10 4 12 6 14 of the upper right
vmrg $rgbl, $abl, $bbl[0q]                   ; red and green, pixels 0 8 2 10 4 12 6 14 of the lower left
vmrg $rgbr, $abr, $bbr[0q]                   ; red and green, pixels 0 8 2 10 4 12 6 14 of the lower right
vmrg $z, $z0, $z1[0q]                        ; the Z words of the upper left pixels, the same order
addiu %o, zero, 0xAA                         ; the odd elements
ctc2 %o, $1                                  ; VCC
vmrg $batl, $btl, $atl[1q]                   ; blue and alpha
vmrg $batr, $btr, $atr[1q]                   ; blue and alpha
vmrg $babl, $bbl, $abl[1q]                   ; blue and alpha
vmrg $babr, $bbr, $abr[1q]                   ; blue and alpha
vxor $mxtl, $rgtl, $kp[3]                    ; x: 128 is 0, and turned round
vmudn $gtl, $rgtl, $kp[4]                    ; green up into the high byte
vxor $mztl, $batl, $kp[3]                    ; z
vxor $mytl, $gtl, $kp[3]                     ; y
vmulf $ttl, $mxtl, $mxtl                     ; the length squared ...
vmacf $ttl, $mytl, $mytl                     ; 
vmacf $ttl, $mztl, $mztl                     ; ... 1 to 2 times 0.4835
vmulf $qtl, $ttl, $kp[2]                     ; 1 / the length, by a parabola
vadd $qtl, $qtl, $kp[1]                      ; 
vmulf $qtl, $qtl, $ttl                       ; 
vadd $qtl, $qtl, $kp[0]                      ; 
vmulf $nxtl, $mxtl, $qtl                     ; x, 0.42 long
sqv $nxtl[0], 0(t0)                          ; the upper left pixels, x @W:raw
vmulf $nytl, $mytl, $qtl                     ; y, 0.42 long
sqv $nytl[0], 16(t0)                         ; the upper left pixels, y @W:raw
vmulf $nztl, $mztl, $qtl                     ; z, 0.42 long
sqv $nztl[0], 32(t0)                         ; the upper left pixels, z @W:raw
vxor $mxtr, $rgtr, $kp[3]                    ; x: 128 is 0, and turned round
vmudn $gtr, $rgtr, $kp[4]                    ; green up into the high byte
vxor $mztr, $batr, $kp[3]                    ; z
vxor $mytr, $gtr, $kp[3]                     ; y
vmulf $ttr, $mxtr, $mxtr                     ; the length squared ...
vmacf $ttr, $mytr, $mytr                     ; 
vmacf $ttr, $mztr, $mztr                     ; ... 1 to 2 times 0.4835
vmulf $qtr, $ttr, $kp[2]                     ; 1 / the length, by a parabola
vadd $qtr, $qtr, $kp[1]                      ; 
vmulf $qtr, $qtr, $ttr                       ; 
vadd $qtr, $qtr, $kp[0]                      ; 
vmulf $nxtr, $mxtr, $qtr                     ; x, 0.42 long
sqv $nxtr[0], 48(t0)                         ; the upper right, x @W:raw
vmulf $nytr, $mytr, $qtr                     ; y, 0.42 long
sqv $nytr[0], 64(t0)                         ; the upper right, y @W:raw
vmulf $nztr, $mztr, $qtr                     ; z, 0.42 long
sqv $nztr[0], 80(t0)                         ; the upper right, z @W:raw
vxor $mxbl, $rgbl, $kp[3]                    ; x: 128 is 0, and turned round
vmudn $gbl, $rgbl, $kp[4]                    ; green up into the high byte
vxor $mzbl, $babl, $kp[3]                    ; z
vxor $mybl, $gbl, $kp[3]                     ; y
vmulf $tbl, $mxbl, $mxbl                     ; the length squared ...
vmacf $tbl, $mybl, $mybl                     ; 
vmacf $tbl, $mzbl, $mzbl                     ; ... 1 to 2 times 0.4835
vmulf $qbl, $tbl, $kp[2]                     ; 1 / the length, by a parabola
vadd $qbl, $qbl, $kp[1]                      ; 
vmulf $qbl, $qbl, $tbl                       ; 
vadd $qbl, $qbl, $kp[0]                      ; 
vmulf $nxbl, $mxbl, $qbl                     ; x, 0.42 long
sqv $nxbl[0], 96(t0)                         ; the lower left, x @W:raw
vmulf $nybl, $mybl, $qbl                     ; y, 0.42 long
sqv $nybl[0], 112(t0)                        ; the lower left, y @W:raw
vmulf $nzbl, $mzbl, $qbl                     ; z, 0.42 long
sqv $nzbl[0], 0(t2)                          ; the lower left, z
vxor $mxbr, $rgbr, $kp[3]                    ; x: 128 is 0, and turned round
vmudn $gbr, $rgbr, $kp[4]                    ; green up into the high byte
vxor $mzbr, $babr, $kp[3]                    ; z
vxor $mybr, $gbr, $kp[3]                     ; y
vmulf $tbr, $mxbr, $mxbr                     ; the length squared ...
vmacf $tbr, $mybr, $mybr                     ; 
vmacf $tbr, $mzbr, $mzbr                     ; ... 1 to 2 times 0.4835
vmulf $qbr, $tbr, $kp[2]                     ; 1 / the length, by a parabola
vadd $qbr, $qbr, $kp[1]                      ; 
vmulf $qbr, $qbr, $tbr                       ; 
vadd $qbr, $qbr, $kp[0]                      ; 
vmulf $nxbr, $mxbr, $qbr                     ; x, 0.42 long
sqv $nxbr[0], 16(t2)                         ; the lower right, x
vmulf $nybr, $mybr, $qbr                     ; y, 0.42 long
sqv $nybr[0], 32(t2)                         ; the lower right, y
vmulf $nzbr, $mzbr, $qbr                     ; z, 0.42 long
sqv $nzbr[0], 48(t2)                         ; the lower right, z
vand $h, $z, $kd[0]                          ; the mantissa x 4
vsub $h, $h, $kd[1]                          ; less 16384
vmudh $h, $h, $kd[2]                         ; x -2: 32768 at the near plane
vmudm $h4, $h, $kd[3]                        ; a 16th
vlt $j, $z, $zero                            ; bit 15 of the exponent
vmrg $h, $h4, $h                             ; 
vmudn $y1, $z, $kp[5]                        ; the next bit up
vmudm $h2, $h, $kd[4]                        ; a quarter
vlt $j, $y1, $zero                           ; 
vmrg $h, $h2, $h                             ; 
vmudn $y2, $y1, $kp[5]                       ; the last one
vmudm $h1, $h, $kd[5]                        ; a half
vlt $j, $y2, $zero                           ; 
vmrg $h, $h1, $h                             ; 32768 x (far - depth)
vmudm $h, $h, $kd[6]                         ; x (far - near) / far
vadd $h, $h, $kd[7]                          ; + near / far: 32768 x near / w
vrcp $rl, $v0, $h[0]                         ; 2^31 / it @M
vrcph $rh, $v0, $zero[0]                     ; @M
vrcp $rl, $v1, $h[1]                         ; 2^31 / it
vrcph $rh, $v1, $zero[1]                     ; 
vrcp $rl, $v2, $h[2]                         ; 2^31 / it
vrcph $rh, $v2, $zero[2]                     ; 
vrcp $rl, $v3, $h[3]                         ; 2^31 / it
vrcph $rh, $v3, $zero[3]                     ; 
vrcp $rl, $v4, $h[4]                         ; 2^31 / it
vrcph $rh, $v4, $zero[4]                     ; 
vrcp $rl, $v5, $h[5]                         ; 2^31 / it
vrcph $rh, $v5, $zero[5]                     ; 
vrcp $rl, $v6, $h[6]                         ; 2^31 / it
vrcph $rh, $v6, $zero[6]                     ; 
vrcp $rl, $v7, $h[7]                         ; 2^31 / it
vrcph $rh, $v7, $zero[7]                     ; 
vmudl $w, $rl, $kp[6]                        ; w in 1473rds
vmadn $w, $rh, $kp[6]                        ; 
lqv $cx[0], 0(t3)                            ; the columns' part of the way, x
vadd $rx, $cx, $way[0]                       ; the way through each upper left pixel, x
lqv $cy[0], 16(t3)                           ; the columns' part of the way, y
vadd $ry, $cy, $way[1]                       ; the way through each upper left pixel, y
lqv $cz[0], 32(t3)                           ; the columns' part of the way, z
vadd $rz, $cz, $way[2]                       ; the way through each upper left pixel, z
vmudm $px, $rx, $w                           ; the place from the eye, 512ths, x
vmudm $py, $ry, $w                           ; the place from the eye, 512ths, y
vmudm $pz, $rz, $w                           ; the place from the eye, 512ths, z
vmulf $t, $rx, $rx                           ; the way's length squared
vmacf $t, $ry, $ry                           ; 
vmacf $t, $rz, $rz                           ; 
vmulf $q, $t, $kp[2]                         ; 1 / the length
vadd $q, $q, $kp[1]                          ; 
vmulf $q, $q, $t                             ; 
vadd $q, $q, $kp[0]                          ; 
vmulf $ux, $rx, $q                           ; the way 0.42 long, x
vmulf $uy, $ry, $q                           ; the way 0.42 long, y
vmulf $uz, $rz, $q                           ; the way 0.42 long, z
lqv $am[0], 144(t3)                          ; the light everywhere
vadd $s0, $zero, $am[4]                      ; the sums begin with it, red
sqv $s0[0], 64(t2)                           ; 
sqv $s0[0], 112(t2)                          ; 
sqv $s0[0], 160(t2)                          ; 
sqv $s0[0], 208(t2)                          ; 
vadd $s1, $zero, $am[5]                      ; the sums begin with it, green
sqv $s1[0], 80(t2)                           ; 
sqv $s1[0], 128(t2)                          ; 
sqv $s1[0], 176(t2)                          ; 
sqv $s1[0], 224(t2)                          ; 
vadd $s2, $zero, $am[6]                      ; the sums begin with it, blue
sqv $s2[0], 96(t2)                           ; 
sqv $s2[0], 144(t2)                          ; 
sqv $s2[0], 192(t2)                          ; 
sqv $s2[0], 240(t2)                          ; 
