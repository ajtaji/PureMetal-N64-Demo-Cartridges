# reach: does a light reach any of the 8 quads of the group? (vsched.py)
# IN: t8 the light (x y z from the eye in 512ths, 64 / its radius, red green blue, its shine), $v1 - $v3 the places.
# OUT: at 0: none; $v9 the light, $v10 - $v12 the places less the light, 1.0 a radius, $v13 the distance squared
#! vpool 14-29
#! pin $px $v1
#! pin $py $v2
#! pin $pz $v3
#! pin $l $v9
#! pin $ex $v10
#! pin $ey $v11
#! pin $ez $v12
#! pin $d $v13
#! pin $k $v7
#! in $px $py $pz $k
#! out $l $ex $ey $ez $d
lqv $l[0], 0(t8)                             ; the light
vsub $fx, $px, $l[0]                         ; from the light to the place, x
vsub $fy, $py, $l[1]                         ; from the light to the place, y
vsub $fz, $pz, $l[2]                         ; from the light to the place, z
vmudh $ex, $fx, $l[3]                        ; 1.0 is its radius; held there
vmudh $ey, $fy, $l[3]                        ; 1.0 is its radius; held there
vmudh $ez, $fz, $l[3]                        ; 1.0 is its radius; held there
vmulf $d, $ex, $ex                           ; the distance squared
vmacf $d, $ey, $ey                           ; 
vmacf $d, $ez, $ez                           ; 
vlt $j, $d, $k[5]                            ; below 1?
cfc2 at, $1                                  ; 
