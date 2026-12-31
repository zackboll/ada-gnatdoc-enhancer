with Ada.Streams;
with OpenCV.Core.Fixed_Matrices;
with OpenCV.Core.Generic_Matrix_Vector_Products;
with OpenCV.Core.Generic_Quaternions;
with OpenCV.Core.Vectors;

--  Affine transformations p -> L * p + t over the application's own types,
--  including types of a GNAT dimension system. L is a dimensionless 3 x 3
--  linear part and t a translation in the application's position quantity.
--  The two are stored separately, so no 4 x 4 matrix has to hold elements of
--  different dimensions.
--
--  Evaluation. Composition, inversion, singularity and rigidity tests involve
--  only the dimensionless linear part and are evaluated by
--  OpenCV.Core.Affine_Transforms; quaternion conversions are evaluated by the
--  caller's Quaternions instance. Vectors of physical quantities are not sent
--  to native code: they are multiplied in Ada through the caller's
--  OpenCV.Core.Generic_Matrix_Vector_Products instances, so GNAT checks their
--  dimensions. The package adds no C ABI entry point.
--
--  Conventions, as in OpenCV.Core.Affine_Transforms: column vectors, matrices
--  indexed (Row, Column) from zero, A * B applies B first, and a value holding
--  the pose of frame B in frame A maps B coordinates to A coordinates.
--
--  Points and free vectors. Transform_Point maps a position: L * p + t.
--  Transform_Vector maps a free vector (a direction, displacement, velocity,
--  acceleration or angular velocity): L * v. The translation is never added
--  to a free vector. Surface normals under non-rigid transformations need the
--  inverse transpose instead. Angular velocity is a pseudovector: L * v is its
--  transformation only when L is a proper rotation.
--
--  A displacement has the Ada type of a position, so the compiler cannot tell
--  them apart. Transform a displacement with an instance of Free_Vectors over
--  Positions and Position_Products, not with Transform_Point.
--
--  Static transformations only. A value is a fixed map between two frames.
--  When the frames move relative to each other, velocities and accelerations
--  acquire further terms (the velocity of the origin, the transport term
--  omega x r, and the Coriolis, centripetal and Euler terms). This package
--  does not model them; the application must add them.
--
--  General and rigid transformations. From_Linear accepts any finite L, which
--  may scale, shear, reflect or be singular. From_Rotation_Matrix and
--  From_Quaternion give rigid transformations, whose L is a proper rotation.
--  Rotation_Matrix and To_Quaternion extract the rotation of a rigid value
--  and reject every other value.
--
--  Dimensions. The elements of Positions and of Free_Vectors quantities may
--  carry a dimension. Real_Type, Matrices and Vectors may not: the instance is
--  rejected. Position elements must statically match Real_Type, which every
--  subtype of a GNAT dimension system does and a distinct derived type does
--  not. Without a dimension system, separate Vectors instances still keep
--  positions, velocities and directions apart by type. The limits of GNAT
--  dimension checking listed in OpenCV.Core.Generic_Quaternions apply. GNAT
--  checks dimensions when it compiles an instance, not in semantics-only mode.
--
--  Precision. Real_Type is IEEE binary32 or binary64 without a range
--  constraint, as the Quaternions instance requires.
--
--  Errors. Inputs and results must be finite; violations raise OpenCV_Error.
--  Translation arithmetic is evaluated directly in Real_Type, so an
--  overflowing intermediate term raises OpenCV_Error even when the exact
--  result would be representable. A Transform value produced by this package
--  never holds NaN or infinity, and stream input enforces the same invariant.
--
--  Streams. 'Write and 'Output write 12 numbers, the rows of [L t] in order,
--  each with the predefined 'Write of Float32_Value or Float64_Value. There is
--  no header, unit or precision marker: translations are the numbers of the
--  application's own unit, so writer and reader must agree on it. 'Read and
--  'Input raise Ada.IO_Exceptions.Data_Error for NaN or infinity, after all 12
--  numbers have been consumed, and Ada.IO_Exceptions.End_Error for truncated
--  input. A failed 'Read leaves its target unchanged. Copies of the object
--  representation, such as unchecked conversions or Ada.Sequential_IO, are not
--  validated.
--
--  Availability. OpenCV 4.1 through 5.1. From_Quaternion and To_Quaternion
--  need OpenCV 4.5.1.
--
--  Example. tests/probes/dimensional_affine_example.adb is a complete program
--  using an application-defined dimension system and System.Dim.Generic_Mks.
--
--     package DCM is new OpenCV.Core.Fixed_Matrices (Units.Real, 3, 3);
--     package Axes is new OpenCV.Core.Vectors (Units.Real, 3);
--     package Positions is new OpenCV.Core.Vectors (Units.Length, 3);
--     package Velocities is new OpenCV.Core.Vectors (Units.Speed, 3);
--     package Attitude is new
--       OpenCV.Core.Generic_Quaternions (Units.Real, DCM, Axes);
--     package Position_Products is new
--       OpenCV.Core.Generic_Matrix_Vector_Products
--         (Units.Real, DCM, Positions);
--     package Velocity_Products is new
--       OpenCV.Core.Generic_Matrix_Vector_Products
--         (Units.Real, DCM, Velocities);
--     package Poses is new
--       OpenCV.Core.Generic_Affine_Transforms
--         (Units.Real, DCM, Axes, Attitude, Positions, Position_Products);
--     package Pose_Velocities is new
--       Poses.Free_Vectors (Velocities, Velocity_Products);
--
--     Pose : constant Poses.Transform := Poses.From_Quaternion (Q, Origin);
--     P    : constant Positions.Vector := Poses.Transform_Point (Pose, Local);
--     V    : constant Velocities.Vector :=
--       Pose_Velocities.Transform_Vector (Pose, Local_Velocity);
--
--  @formal Real_Type Dimensionless IEEE binary32 or binary64 type.
--  @formal Matrices The caller's 3 x 3 matrix package.
--  @formal Vectors The caller's dimensionless 3-component vector package.
--  @formal Quaternions The caller's quaternion package over the three above.
--  @formal Positions The caller's vector package for positions and
--  translations.
--  @formal Position_Products The caller's product of Matrices and Positions.

generic
   --  Dimensionless IEEE binary32 or binary64 type of the linear part.
   type Real_Type is digits <>;
   --  The caller's 3 x 3 matrix package, for linear parts and rotations.
   with package Matrices is new
     OpenCV.Core.Fixed_Matrices
       (Element_Type => Real_Type,
        Row_Count    => 3,
        Column_Count => 3);
   --  The caller's dimensionless vector package, for directions.
   with package Vectors is new
     OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
   --  The caller's quaternion package over Real_Type, Matrices and Vectors.
   with package Quaternions is new
     OpenCV.Core.Generic_Quaternions
       (Real_Type => Real_Type,
        Matrices  => Matrices,
        Vectors   => Vectors);
   --  The caller's vector package for positions, optionally dimensioned.
   with package Positions is new
     OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
   --  The caller's product of Matrices and Positions.
   with package Position_Products is new
     OpenCV.Core.Generic_Matrix_Vector_Products
       (Real_Type => Real_Type,
        Matrices  => Matrices,
        Vectors   => Positions);
package OpenCV.Core.Generic_Affine_Transforms is

   --  Affine transformation p -> L * p + t. The default value is the
   --  identity. Predefined "=" compares L and t exactly.
   type Transform is private;

   --  Default Is_Rigid tolerance, and the limit applied by
   --  From_Rotation_Matrix, Rotation_Matrix and To_Quaternion: 1.0E-4 for
   --  binary32 and 1.0E-8 for binary64.
   Rigid_Tolerance : constant Quaternions.Tolerance_Value :=
     (if Real_Type'Machine_Mantissa = 24 then 1.0E-4 else 1.0E-8);

   --  Default Inverse limit on the ratio of the smallest to the largest
   --  singular value of L: 1.0E-6 for binary32 and 1.0E-12 for binary64.
   Singular_Tolerance : constant Quaternions.Tolerance_Value :=
     (if Real_Type'Machine_Mantissa = 24 then 1.0E-6 else 1.0E-12);

   --  The identity transformation.
   --  @return The identity.
   function Identity return Transform;

   --  General transformation p -> Linear * p + Translation.
   --  @param Linear Any finite 3 x 3 matrix.
   --  @param Translation The image of the origin.
   --  @return The transformation.
   --  @exception OpenCV_Error Raised when an input is not finite.
   function From_Linear
     (Linear : Matrices.Matrix; Translation : Positions.Vector)
      return Transform;

   --  Rigid transformation from a rotation (direction cosine) matrix.
   --  @param Rotation A proper rotation matrix within Rigid_Tolerance.
   --  @param Translation The image of the origin.
   --  @return The transformation.
   --  @exception OpenCV_Error Raised when Rotation is not a finite proper
   --  rotation or Translation is not finite.
   function From_Rotation_Matrix
     (Rotation : Matrices.Matrix; Translation : Positions.Vector)
      return Transform;

   --  Rigid transformation from a quaternion. The quaternion is normalized,
   --  and Q and -Q give the same value.
   --  @param Rotation The orientation; it need not be unit length.
   --  @param Translation The image of the origin.
   --  @return The transformation.
   --  @exception OpenCV_Error Raised when quaternions are unavailable, an
   --  input is not finite, or the quaternion norm is below 1.0E-6 or
   --  overflows.
   function From_Quaternion
     (Rotation : Quaternions.Quaternion; Translation : Positions.Vector)
      return Transform;

   --  The linear part L. It is a rotation only when Is_Rigid is True.
   --  @param Value The transformation.
   --  @return The linear part, in the caller's matrix type.
   function Linear_Part (Value : Transform) return Matrices.Matrix;

   --  The translation t, the image of the origin.
   --  @param Value The transformation.
   --  @return The translation, in the caller's position type.
   function Translation (Value : Transform) return Positions.Vector;

   --  Apply Right first, then Left.
   --  @param Left The transformation applied second.
   --  @param Right The transformation applied first.
   --  @return The composed transformation.
   --  @exception OpenCV_Error Raised when the result overflows.
   function "*" (Left, Right : Transform) return Transform;

   --  The transformation equivalent to applying First, then Second.
   --  @param First The transformation applied first.
   --  @param Second The transformation applied second.
   --  @return Second * First.
   --  @exception OpenCV_Error Raised when the result overflows.
   function Compose (First, Second : Transform) return Transform;

   --  Inverse of a general affine transformation. The linear part is inverted
   --  by OpenCV.Core.Affine_Transforms.Inverse, with its rejection rules
   --  (exact singularity at every tolerance, ill-conditioning and native
   --  numerical singularity); the inverse translation is -(L**-1 * t).
   --  @param Value The transformation to invert.
   --  @param Tolerance Reciprocal condition limit, in 0.0 .. 1.0.
   --  @return The inverse.
   --  @exception OpenCV_Error Raised when L is rejected, Tolerance is not in
   --  0.0 .. 1.0, or the result overflows.
   function Inverse
     (Value     : Transform;
      Tolerance : Quaternions.Tolerance_Value := Singular_Tolerance)
      return Transform;

   --  Maps a position: L * Point + t.
   --  @param Value The transformation.
   --  @param Point The position.
   --  @return The transformed position.
   --  @exception OpenCV_Error Raised when the input is not finite or the
   --  result overflows.
   function Transform_Point
     (Value : Transform; Point : Positions.Vector) return Positions.Vector;

   --  Maps a dimensionless direction: L * Vector. Translation is not added.
   --  Use Free_Vectors for vectors of physical quantities.
   --  @param Value The transformation.
   --  @param Vector The direction.
   --  @return The transformed direction.
   --  @exception OpenCV_Error Raised when the input is not finite or the
   --  result overflows.
   function Transform_Vector
     (Value : Transform; Vector : Vectors.Vector) return Vectors.Vector;

   --  Whether L is orthonormal within Tolerance with a positive determinant.
   --  @param Value The transformation.
   --  @param Tolerance Largest accepted element of abs (L * L^T - I), in
   --  0.0 .. 1.0.
   --  @return True for a proper rotation plus translation.
   --  @exception OpenCV_Error Raised when Tolerance is not in 0.0 .. 1.0.
   function Is_Rigid
     (Value     : Transform;
      Tolerance : Quaternions.Tolerance_Value := Rigid_Tolerance)
      return Boolean;

   --  The rotation of a rigid transformation.
   --  @param Value A transformation that Is_Rigid accepts with
   --  Rigid_Tolerance.
   --  @return The rotation matrix.
   --  @exception OpenCV_Error Raised when Value is not rigid.
   function Rotation_Matrix (Value : Transform) return Matrices.Matrix;

   --  The orientation of a rigid transformation as a unit quaternion with
   --  W >= 0.
   --  @param Value A rigid transformation.
   --  @return The quaternion.
   --  @exception OpenCV_Error Raised when Value is not rigid or quaternions
   --  are unavailable.
   function To_Quaternion (Value : Transform) return Quaternions.Quaternion;

   --  Transformation of free vectors holding one physical quantity, using the
   --  caller's vector and product packages. Instantiate once per quantity.
   --  @formal Quantities The caller's vector package for the quantity.
   --  @formal Quantity_Products The caller's product of Matrices and
   --  Quantities.
   generic
      --  The caller's 3-component vector package, optionally dimensioned.
      with package Quantities is new
        OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
      --  The caller's product of Matrices and Quantities.
      with package Quantity_Products is new
        OpenCV.Core.Generic_Matrix_Vector_Products
          (Real_Type => Real_Type,
           Matrices  => Matrices,
           Vectors   => Quantities);
   package Free_Vectors is

      --  Maps a free vector: L * Vector. Translation is not added.
      --  @param Value The transformation.
      --  @param Vector The free vector.
      --  @return The transformed vector, in the type of Vector.
      --  @exception OpenCV_Error Raised when the input is not finite or the
      --  result overflows.
      function Transform_Vector
        (Value : Transform; Vector : Quantities.Vector)
         return Quantities.Vector;

   end Free_Vectors;

   --  Explicit conversion to and from the 4 x 4 homogeneous matrix
   --
   --     [ L  t / u ]
   --     [ 0    1   ]
   --
   --  whose elements are all plain numbers. u is the translation unit, given
   --  by Translation_Unit: it states what 1.0 in column 3 means. For positions
   --  in metres, (m, m, m) gives a matrix in metres and
   --  (1.0E-3 * m, 1.0E-3 * m, 1.0E-3 * m) one in millimetres. Point
   --  coordinates multiplied by the matrix must use the same unit. The three
   --  components must be equal, positive and finite, because unequal units
   --  would also rescale L. GNAT rejects a unit whose dimension differs from
   --  that of Positions. There is no default unit.
   --
   --  t / u and its inverse are rounded, so From_Matrix (To_Matrix (T))
   --  returns T exactly only when both operations are exact, for example when
   --  u is a power of two and no result is subnormal.
   --  @formal Homogeneous_Matrices The caller's 4 x 4 matrix package.
   --  @formal Translation_Unit The translation unit, repeated for each axis.
   generic
      --  The caller's 4 x 4 matrix package over dimensionless values.
      with package Homogeneous_Matrices is new
        OpenCV.Core.Fixed_Matrices
          (Element_Type => Real_Type,
           Row_Count    => 4,
           Column_Count => 4);
      --  The translation unit, repeated for each axis.
      Translation_Unit : Positions.Vector;
   package Homogeneous is

      --  The homogeneous matrix of Value.
      --  @param Value The transformation.
      --  @return The matrix; row 3 is (0, 0, 0, 1).
      --  @exception OpenCV_Error Raised when Translation_Unit is invalid or
      --  t / u overflows.
      function To_Matrix
        (Value : Transform) return Homogeneous_Matrices.Matrix;

      --  The transformation of an affine homogeneous matrix.
      --  @param Matrix Finite matrix whose row 3 is exactly (0, 0, 0, 1).
      --  @return The transformation.
      --  @exception OpenCV_Error Raised when Translation_Unit is invalid,
      --  Matrix is not finite and affine, or a translation overflows.
      function From_Matrix
        (Matrix : Homogeneous_Matrices.Matrix) return Transform;

   end Homogeneous;

private

   --  The numbers of a translation without their dimension, for the zero
   --  translation and the stream representation. Array type conversions to and
   --  from Positions.Vector are not dimension checked, and GNAT rejects a
   --  literal aggregate of a dimensioned vector here; zero has every
   --  dimension.
   type Numbers is array (Positions.Component_Index) of Real_Type;
   Zero_Numbers : constant Numbers := (others => 0.0);

   --  Invariant: every element of Linear and Offset is finite.
   type Transform is record
      Linear : Matrices.Matrix :=
        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0));
      Offset : Positions.Vector := Positions.Vector (Zero_Numbers);
   end record;

   --  The predefined stream attributes would bypass the invariant. The
   --  subprograms below store 12 values, the rows of [L t] in order, each as
   --  Float32_Value or Float64_Value, with no header or precision marker.

   --  Implements Transform'Read.
   --  @param Stream The source.
   --  @param Item The validated value; unchanged on failure.
   --  @exception Ada.IO_Exceptions.Data_Error Raised for a non-finite value.
   --  @exception Ada.IO_Exceptions.End_Error Raised for truncated input.
   procedure Read
     (Stream : not null access Ada.Streams.Root_Stream_Type'Class;
      Item   : out Transform);

   --  Implements Transform'Write.
   --  @param Stream The destination.
   --  @param Item The value written as 12 values.
   procedure Write
     (Stream : not null access Ada.Streams.Root_Stream_Type'Class;
      Item   : Transform);

   for Transform'Read use Read;
   for Transform'Write use Write;

end OpenCV.Core.Generic_Affine_Transforms;
