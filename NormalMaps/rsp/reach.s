lqv $v9[0], 0(t8) ; the light
vsub $v14, $v1, $v9[0] ; from the light to the place, x
vsub $v15, $v2, $v9[1] ; from the light to the place, y
vsub $v16, $v3, $v9[2] ; from the light to the place, z
vmudh $v10, $v14, $v9[3] ; 1.0 is its radius; held there
vmudh $v11, $v15, $v9[3] ; 1.0 is its radius; held there
vmudh $v12, $v16, $v9[3] ; 1.0 is its radius; held there
vmulf $v13, $v10, $v10 ; the distance squared
vmacf $v13, $v11, $v11 ; 
vmacf $v13, $v12, $v12 ; 
vlt $v14, $v13, $v7[5] ; below 1?
cfc2 at, $1 ; 
