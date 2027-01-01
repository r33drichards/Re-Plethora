(module
  ;; [0,65536) weights, [65536,66048) activations, [66048,68096) results.
  (memory (export "memory") 2)
  ;; The benchmark passes raw buffers and calls project directly on the warm
  ;; reactor. There is no remote service, command loop, or interface dispatch.
  (data (i32.const 70000) "\02\00\00\00{}")
  (func (export "crab_schema") (result i32) i32.const 70000)
  (func (export "project")
    (local $r i32) (local $c i32) (local $acc i32)
    (loop $row
      (local.set $acc (i32.const 0))
      (local.set $c (i32.const 0))
      (loop $column
        (local.set $acc (i32.add (local.get $acc)
          (i32.mul
            (i32.shr_s
              (i32.shl
                (i32.load8_u
                  (i32.add
                    (i32.shl (local.get $r) (i32.const 7))
                    (i32.shr_u (local.get $c) (i32.const 2))))
                (i32.sub (i32.const 30)
                  (i32.shl (i32.and (local.get $c) (i32.const 3)) (i32.const 1))))
              (i32.const 30))
            (i32.load8_s offset=65536 (local.get $c)))))
        (local.set $c (i32.add (local.get $c) (i32.const 1)))
        (br_if $column (i32.lt_u (local.get $c) (i32.const 512))))
      (i32.store offset=66048 (i32.shl (local.get $r) (i32.const 2)) (local.get $acc))
      (local.set $r (i32.add (local.get $r) (i32.const 1)))
      (br_if $row (i32.lt_u (local.get $r) (i32.const 512))))))
