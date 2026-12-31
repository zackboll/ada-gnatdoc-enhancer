with OpenCV.Core.Fixed_Matrices;
with OpenCV.Core.Vectors;

--  Products of a dimensionless 3 x 3 matrix and a 3-component vector, using
--  the caller's own matrix and vector packages. The result has the caller's
--  exact vector type, so a vector of positions stays a vector of positions.
--  The package is pure Ada: it allocates no Mat, calls no native code and
--  works on every supported OpenCV release.
--
--  Instantiate it once for each vector package, for example one instance for
--  positions and one for velocities. Add a use clause for an instance to
--  write "R * Position".
--
--  Dimensions. Vectors may hold any one physical quantity, or plain numbers.
--  Matrices must be dimensionless: GNAT rejects the instance otherwise. GNAT
--  performs that check when it compiles the instance; semantics-only mode
--  (-gnatc) does not. GNAT dimension checking also does not cover array type
--  conversions, so converting one vector type to another is not detected.
--
--  Matrix or rotation. Multiply and "*" accept any finite matrix, including
--  scales, shears and reflections. Rotate additionally requires a proper
--  rotation matrix, and therefore preserves lengths within its tolerance.
--
--  Validation. Every matrix and vector element must be finite and within the
--  range of Real_Type, and every result element must be finite; violations
--  raise OpenCV_Error. Each result is evaluated directly in the element
--  precision, so an overflowing intermediate term raises OpenCV_Error even
--  when the exact result would be representable. Matrix and vector elements
--  must statically match Real_Type, so a range-constrained quantity subtype
--  cannot be used with an unconstrained Real_Type. A finite result outside a
--  range constraint of Real_Type itself raises Constraint_Error.
--
--  Suppressed checks. These exceptions do not depend on the application's
--  check policy: they are also raised when the instance is compiled with
--  -gnatp or under pragma Suppress. Checks in the application's own code,
--  such as converting a value to a constrained subtype before a call, follow
--  the application's policy.
--
--  @formal Real_Type Floating-point type of the matrix and vector elements.
--  @formal Matrices The caller's 3 x 3 matrix package.
--  @formal Vectors The caller's 3-component vector package.

generic
   --  Floating-point type of the matrix and vector elements.
   type Real_Type is digits <>;
   --  The caller's 3 x 3 matrix package over dimensionless Real_Type values.
   with package Matrices is new
     OpenCV.Core.Fixed_Matrices
       (Element_Type => Real_Type,
        Row_Count    => 3,
        Column_Count => 3);
   --  The caller's 3-component vector package, optionally dimensioned.
   with package Vectors is new
     OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
package OpenCV.Core.Generic_Matrix_Vector_Products is

   --  Matrix product with Right as a column vector.
   --  @param Left A dimensionless 3 x 3 matrix, indexed (Row, Column).
   --  @param Right The column vector.
   --  @return Left * Right, in the dimension of Right.
   --  @exception OpenCV_Error Raised when an element is not a finite value
   --  of Real_Type, or a result is not finite.
   --  @exception Constraint_Error Raised when a finite result is outside a
   --  range constraint of Real_Type.
   function Multiply
     (Left : Matrices.Matrix; Right : Vectors.Vector) return Vectors.Vector;

   --  Operator form of Multiply.
   --  @param Left A dimensionless 3 x 3 matrix.
   --  @param Right The column vector.
   --  @return Left * Right, in the dimension of Right.
   --  @exception OpenCV_Error As for Multiply.
   function "*"
     (Left : Matrices.Matrix; Right : Vectors.Vector) return Vectors.Vector
   renames Multiply;

   --  Rigid rotation of Vector by a proper rotation matrix. Every element of
   --  Rotation * Transpose (Rotation) - I must lie within 1.0E-4 (1.0E-8
   --  when Real_Type is wider than single precision) and the determinant
   --  must be positive. These are the limits that
   --  OpenCV.Core.Quaternions.From_Rotation_Matrix applies.
   --  @param Rotation A rotation matrix acting on column vectors.
   --  @param Vector The vector to rotate.
   --  @return The rotated vector, in the dimension of Vector.
   --  @exception OpenCV_Error Raised when Rotation is not a proper rotation
   --  matrix, an element is not a finite value of Real_Type, or a result is
   --  not finite.
   --  @exception Constraint_Error As for Multiply.
   function Rotate
     (Rotation : Matrices.Matrix; Vector : Vectors.Vector)
      return Vectors.Vector;

end OpenCV.Core.Generic_Matrix_Vector_Products;
