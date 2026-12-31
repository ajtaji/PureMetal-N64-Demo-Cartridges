# out: the stone's colour x the light into the picture, 32 pixels (vsched.py)
# IN: a4 the group's two rows of the picture (16 bits a pixel), t2 the sums, t3 the numbers, a5 the row pattern of the dither
#! vpool 0-6 9-29
#! spool a6 a7
#! pin $zero $v31
#! in $zero
lqv $k[0], 96(t3)                            ; the numbers
lqv $q[0], 0(a5)                             ; the dither's part of the quads
lqv $dd[0], 160(t3)                          ; and of the four pixels in each
lqv $a0[0], 0(a4)                            ; pixels 0 - 7
lqv $b0[0], 16(a4)                           ; 8 - 15
lqv $a1[0], 32(a4)                           ; pixels 0 - 7
lqv $b1[0], 48(a4)                           ; 8 - 15
addiu %e, zero, 0x55                         ; the even elements
ctc2 %e, $1                                  ; VCC
vmrg $wtl, $a0, $b0[0q]                      ; pixels 0 8 2 10 4 12 6 14
vmrg $wbl, $a1, $b1[0q]                      ; the row below
addiu %o, zero, 0xAA                         ; the odd
ctc2 %o, $1                                  ; VCC
vmrg $wtr, $b0, $a0[1q]                      ; 1 9 3 11 5 13 7 15
vmrg $wbr, $b1, $a1[1q]                      ; the row below
lqv $s0tl[0], 64(t2)                         ; the upper left pixels: the light
lqv $s1tl[0], 80(t2)                         ; the upper left pixels: the light
lqv $s2tl[0], 96(t2)                         ; the upper left pixels: the light
vmudl $rtl, $wtl, $k[7]                      ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $gtl, $wtl, $k[1]                      ; green
vmudn $ltl, $wtl, $k[2]                      ; blue
vand $gtl, $gtl, $k[0]                       ; 
vand $ltl, $ltl, $k[0]                       ; 
vmulf $rtl, $rtl, $s0tl                      ; x the light
vmulf $gtl, $gtl, $s1tl                      ; x the light
vmulf $ltl, $ltl, $s2tl                      ; x the light
vmudh $rtl, $rtl, $k[3]                      ; x 4, held at full
vmudh $gtl, $gtl, $k[3]                      ; x 4, held at full
vmudh $ltl, $ltl, $k[3]                      ; x 4, held at full
vadd $dtl, $q, $dd[0]                        ; the dither
vadd $rtl, $rtl, $dtl                        ; 
vadd $gtl, $gtl, $dtl                        ; 
vadd $ltl, $ltl, $dtl                        ; 
vand $rtl, $rtl, $k[0]                       ; 
vand $gtl, $gtl, $k[0]                       ; 
vand $ltl, $ltl, $k[0]                       ; 
vmudl $otl, $gtl, $k[5]                      ; green into its place
vmadl $otl, $ltl, $k[6]                      ; blue
vmadn $otl, $rtl, $k[4]                      ; red
lqv $s0tr[0], 112(t2)                        ; the upper right: the light
lqv $s1tr[0], 128(t2)                        ; the upper right: the light
lqv $s2tr[0], 144(t2)                        ; the upper right: the light
vmudl $rtr, $wtr, $k[7]                      ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $gtr, $wtr, $k[1]                      ; green
vmudn $ltr, $wtr, $k[2]                      ; blue
vand $gtr, $gtr, $k[0]                       ; 
vand $ltr, $ltr, $k[0]                       ; 
vmulf $rtr, $rtr, $s0tr                      ; x the light
vmulf $gtr, $gtr, $s1tr                      ; x the light
vmulf $ltr, $ltr, $s2tr                      ; x the light
vmudh $rtr, $rtr, $k[3]                      ; x 4, held at full
vmudh $gtr, $gtr, $k[3]                      ; x 4, held at full
vmudh $ltr, $ltr, $k[3]                      ; x 4, held at full
vadd $dtr, $q, $dd[1]                        ; the dither
vadd $rtr, $rtr, $dtr                        ; 
vadd $gtr, $gtr, $dtr                        ; 
vadd $ltr, $ltr, $dtr                        ; 
vand $rtr, $rtr, $k[0]                       ; 
vand $gtr, $gtr, $k[0]                       ; 
vand $ltr, $ltr, $k[0]                       ; 
vmudl $otr, $gtr, $k[5]                      ; green into its place
vmadl $otr, $ltr, $k[6]                      ; blue
vmadn $otr, $rtr, $k[4]                      ; red
lqv $s0bl[0], 160(t2)                        ; the lower left: the light
lqv $s1bl[0], 176(t2)                        ; the lower left: the light
lqv $s2bl[0], 192(t2)                        ; the lower left: the light
vmudl $rbl, $wbl, $k[7]                      ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $gbl, $wbl, $k[1]                      ; green
vmudn $lbl, $wbl, $k[2]                      ; blue
vand $gbl, $gbl, $k[0]                       ; 
vand $lbl, $lbl, $k[0]                       ; 
vmulf $rbl, $rbl, $s0bl                      ; x the light
vmulf $gbl, $gbl, $s1bl                      ; x the light
vmulf $lbl, $lbl, $s2bl                      ; x the light
vmudh $rbl, $rbl, $k[3]                      ; x 4, held at full
vmudh $gbl, $gbl, $k[3]                      ; x 4, held at full
vmudh $lbl, $lbl, $k[3]                      ; x 4, held at full
vadd $dbl, $q, $dd[2]                        ; the dither
vadd $rbl, $rbl, $dbl                        ; 
vadd $gbl, $gbl, $dbl                        ; 
vadd $lbl, $lbl, $dbl                        ; 
vand $rbl, $rbl, $k[0]                       ; 
vand $gbl, $gbl, $k[0]                       ; 
vand $lbl, $lbl, $k[0]                       ; 
vmudl $obl, $gbl, $k[5]                      ; green into its place
vmadl $obl, $lbl, $k[6]                      ; blue
vmadn $obl, $rbl, $k[4]                      ; red
lqv $s0br[0], 208(t2)                        ; the lower right: the light
lqv $s1br[0], 224(t2)                        ; the lower right: the light
lqv $s2br[0], 240(t2)                        ; the lower right: the light
vmudl $rbr, $wbr, $k[7]                      ; red, 5 bits at bit 14 (what is below them does no harm)
vmudn $gbr, $wbr, $k[1]                      ; green
vmudn $lbr, $wbr, $k[2]                      ; blue
vand $gbr, $gbr, $k[0]                       ; 
vand $lbr, $lbr, $k[0]                       ; 
vmulf $rbr, $rbr, $s0br                      ; x the light
vmulf $gbr, $gbr, $s1br                      ; x the light
vmulf $lbr, $lbr, $s2br                      ; x the light
vmudh $rbr, $rbr, $k[3]                      ; x 4, held at full
vmudh $gbr, $gbr, $k[3]                      ; x 4, held at full
vmudh $lbr, $lbr, $k[3]                      ; x 4, held at full
vadd $dbr, $q, $dd[3]                        ; the dither
vadd $rbr, $rbr, $dbr                        ; 
vadd $gbr, $gbr, $dbr                        ; 
vadd $lbr, $lbr, $dbr                        ; 
vand $rbr, $rbr, $k[0]                       ; 
vand $gbr, $gbr, $k[0]                       ; 
vand $lbr, $lbr, $k[0]                       ; 
vmudl $obr, $gbr, $k[5]                      ; green into its place
vmadl $obr, $lbr, $k[6]                      ; blue
vmadn $obr, $rbr, $k[4]                      ; red
addiu %e2, zero, 0x55                        ; the even elements
ctc2 %e2, $1                                 ; VCC
vmrg $x0, $otl, $otr[0q]                     ; pixels 0 - 7
vmrg $x2, $obl, $obr[0q]                     ; 
addiu %o2, zero, 0xAA                        ; the odd
ctc2 %o2, $1                                 ; VCC
vmrg $x1, $otr, $otl[1q]                     ; 8 - 15
vmrg $x3, $obr, $obl[1q]                     ; 
vor $x0, $x0, $dd[7]                         ; the lowest bit: a whole pixel
sqv $x0[0], 0(a4)                            ; 
vor $x1, $x1, $dd[7]                         ; the lowest bit: a whole pixel
sqv $x1[0], 16(a4)                           ; 
vor $x2, $x2, $dd[7]                         ; the lowest bit: a whole pixel
sqv $x2[0], 32(a4)                           ; 
vor $x3, $x3, $dd[7]                         ; the lowest bit: a whole pixel
sqv $x3[0], 48(a4)                           ; 
