with OpenCV.Core.Fixed_Matrices;
with OpenCV.Core.Vectors;

--  Quaternions over the application's own floating-point type, using the
--  application's own rotation matrix and vector packages, including types of
--  a GNAT dimension system. Every quaternion operation is evaluated by
--  OpenCV.Core.Quaternions (native cv::Quatf or cv::Quatd); this package
--  converts at that boundary and adds no quaternion arithmetic. Conventions,
--  availability, numerical range and exceptions are those documented there:
--  W + X i + Y j + Z k, Hamilton product, active right-handed rotation of
--  column vectors, and OpenCV_Error for invalid input or an unavailable
--  native implementation (OpenCV older than 4.5.1).
--
--  Native precision. Real_Type selects cv::Quatf when it is IEEE binary32 and
--  cv::Quatd when it is IEEE binary64, judged by radix, mantissa, exponent
--  limits and denormals rather than by size or digits. Any other format, such
--  as an 80-bit Long_Long_Float, and any type with a range constraint is
--  rejected when the package is instantiated; for bounds that are not static
--  the diagnostic is "condition is not known at compile time".
--
--  Dimensions. Quaternion components, rotation matrices and axis vectors are
--  dimensionless, and the instance is rejected when any of Real_Type,
--  Matrices or Vectors carries a dimension. Vectors of physical quantities
--  are rotated through the nested Rotations package, and keep their type.
--  Angles go through the nested Angles package. GNAT performs these checks
--  when it compiles an instance; semantics-only mode (-gnatc) does not.
--
--  Why angles are records. GNAT checks the dimension of an argument only
--  when the parameter itself is dimensioned, and System.Dim.Mks makes Angle
--  dimensionless: a plain parameter would accept a length. A record
--  component is checked, so angles are passed as (Value => A).
--
--  Limits of the checks. System.Dim.Mks cannot tell a plane angle from a
--  dimensionless ratio, so a ratio is accepted as an angle. GNAT does not
--  check array type conversions, expression function results, or
--  conversions to a type outside the dimension system. Interpolation
--  parameters and tolerances have their own types, which reject a quantity
--  passed directly but not an explicit conversion to those types.
--
--  Example. A complete program using a caller-defined dimension system and
--  System.Dim.Generic_Mks is in tests/probes/dimensional_example.adb.
--
--     package DCM is new OpenCV.Core.Fixed_Matrices (Units.Real, 3, 3);
--     package Axes is new OpenCV.Core.Vectors (Units.Real, 3);
--     package Positions is new OpenCV.Core.Vectors (Units.Length, 3);
--     package Triples is new OpenCV.Core.Vectors (Units.Angle, 3);
--     package Attitude is new
--       OpenCV.Core.Generic_Quaternions (Units.Real, DCM, Axes);
--     package Turns is new
--       Attitude.Angles (Units.Angle, Triples, Units.Radian);
--     package Turn_Positions is new Attitude.Rotations (Positions);
--
--     Q : constant Attitude.Quaternion :=
--       Turns.From_Axis_Angle ((0.0, 0.0, 1.0), (Value => Quarter_Turn));
--     R : constant DCM.Matrix := Attitude.To_Rotation_Matrix (Q);
--     P : constant Positions.Vector := Turn_Positions.Rotate (Q, Start);
--
--  @formal Real_Type Dimensionless IEEE binary32 or binary64 type.
--  @formal Matrices The caller's 3 x 3 rotation matrix package.
--  @formal Vectors The caller's dimensionless 3-component vector package.

generic
   --  Dimensionless IEEE binary32 or binary64 type of the components.
   type Real_Type is digits <>;
   --  The caller's 3 x 3 matrix package; its Matrix type is used directly.
   with package Matrices is new
     OpenCV.Core.Fixed_Matrices
       (Element_Type => Real_Type,
        Row_Count    => 3,
        Column_Count => 3);
   --  The caller's dimensionless vector package, for axes and directions.
   with package Vectors is new
     OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
package OpenCV.Core.Generic_Quaternions is

   --  Quaternion W + X i + Y j + Z k. The default value is the zero
   --  quaternion, which is not a rotation.
   --  @field W Scalar component.
   --  @field X Coefficient of i.
   --  @field Y Coefficient of j.
   --  @field Z Coefficient of k.
   type Quaternion is record
      W, X, Y, Z : Real_Type := 0.0;
   end record;

   --  The identity quaternion 1 + 0i + 0j + 0k.
   Identity : constant Quaternion := (1.0, 0.0, 0.0, 0.0);

   --  Interpolation parameter. Slerp and Nlerp require 0.0 .. 1.0 and raise
   --  OpenCV_Error outside it; the type itself has no range constraint.
   type Fraction is new Real_Type'Base;

   --  Dimensionless tolerance. Same_Rotation requires 0.0 .. 1.0, as
   --  OpenCV.Core.Quaternions does.
   type Tolerance_Value is new Real_Type'Base;

   --  Default Same_Rotation tolerance: 1.0E-5 for binary32 and 1.0E-12 for
   --  binary64, as in OpenCV.Core.Quaternions.
   Default_Tolerance : constant Tolerance_Value :=
     (if Real_Type'Machine_Mantissa = 24 then 1.0E-5 else 1.0E-12);

   --  Reports whether native quaternions are available. Never raises.
   --  @return True when the other operations of this package are available.
   function Is_Available return Boolean;

   --  Component-wise sum.
   --  @param Left The first operand.
   --  @param Right The second operand.
   --  @return Left + Right.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function "+" (Left, Right : Quaternion) return Quaternion;

   --  Component-wise difference.
   --  @param Left The minuend.
   --  @param Right The subtrahend.
   --  @return Left - Right.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function "-" (Left, Right : Quaternion) return Quaternion;

   --  Negation; the same rotation as Right.
   --  @param Right The quaternion to negate.
   --  @return (-W, -X, -Y, -Z).
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function "-" (Right : Quaternion) return Quaternion;

   --  Hamilton product Left * Right. As rotations, Right is applied first.
   --  @param Left The left factor.
   --  @param Right The right factor.
   --  @return The Hamilton product.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function "*" (Left, Right : Quaternion) return Quaternion;

   --  Rotate by First, then by Second: Second * First.
   --  @param First The rotation applied first.
   --  @param Second The rotation applied second.
   --  @return The composed rotation.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Compose (First, Second : Quaternion) return Quaternion;

   --  Conjugate.
   --  @param Value The quaternion.
   --  @return (W, -X, -Y, -Z).
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Conjugate (Value : Quaternion) return Quaternion;

   --  Multiplicative inverse.
   --  @param Value The quaternion.
   --  @return The inverse.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Inverse (Value : Quaternion) return Quaternion;

   --  Euclidean norm.
   --  @param Value The quaternion.
   --  @return The norm.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Norm (Value : Quaternion) return Real_Type;

   --  Unit quaternion with the direction of Value.
   --  @param Value The quaternion.
   --  @return Value / Norm (Value).
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Normalize (Value : Quaternion) return Quaternion;

   --  Four-dimensional dot product.
   --  @param Left The first operand.
   --  @param Right The second operand.
   --  @return The dot product of the components.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Dot (Left, Right : Quaternion) return Real_Type;

   --  Unit quaternion, with W >= 0, of a proper rotation matrix.
   --  @param Matrix A rotation matrix acting on column vectors.
   --  @return The corresponding unit quaternion.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function From_Rotation_Matrix (Matrix : Matrices.Matrix) return Quaternion;

   --  Rotation matrix of the normalized Value, acting on column vectors.
   --  @param Value The quaternion.
   --  @return The rotation matrix, of the caller's matrix type.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function To_Rotation_Matrix (Value : Quaternion) return Matrices.Matrix;

   --  Rotates a dimensionless vector: To_Rotation_Matrix (Value) * Vector.
   --  @param Value The rotation; it need not be unit length.
   --  @param Vector The vector to rotate.
   --  @return The rotated vector.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Rotate
     (Value : Quaternion; Vector : Vectors.Vector) return Vectors.Vector;

   --  Shortest-arc spherical interpolation.
   --  @param Start The starting orientation.
   --  @param Finish The final orientation.
   --  @param T Interpolation parameter in 0.0 .. 1.0.
   --  @return A unit quaternion with the sign convention of Start.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Slerp (Start, Finish : Quaternion; T : Fraction) return Quaternion;

   --  Shortest-arc normalized linear interpolation.
   --  @param Start The starting orientation.
   --  @param Finish The final orientation.
   --  @param T Interpolation parameter in 0.0 .. 1.0.
   --  @return A unit quaternion with the sign convention of Start.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Nlerp (Start, Finish : Quaternion; T : Fraction) return Quaternion;

   --  Rotation equivalence: Q and -Q are the same rotation.
   --  @param Left The first rotation.
   --  @param Right The second rotation.
   --  @param Tolerance Allowance on 1.0 - |Dot|, in 0.0 .. 1.0.
   --  @return True when Left and Right represent the same orientation.
   --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
   function Same_Rotation
     (Left, Right : Quaternion;
      Tolerance   : Tolerance_Value := Default_Tolerance) return Boolean;

   --  Rotation of vectors holding one physical quantity, using the caller's
   --  vector package. Instantiate once per quantity.
   --  @formal Quantity_Vectors The caller's vector package for the quantity.
   generic
      --  The caller's 3-component vector package, optionally dimensioned.
      with package Quantity_Vectors is new
        OpenCV.Core.Vectors (Element_Type => Real_Type, Length => 3);
   package Rotations is

      --  Rotates Vector by the normalized Value. Equal to the product of
      --  To_Rotation_Matrix (Value) and Vector.
      --  @param Value The rotation; it need not be unit length.
      --  @param Vector The vector to rotate.
      --  @return The rotated vector, in the dimension of Vector.
      --  @exception OpenCV_Error As in OpenCV.Core.Quaternions.
      function Rotate
        (Value : Quaternion; Vector : Quantity_Vectors.Vector)
         return Quantity_Vectors.Vector;

   end Rotations;

   --  Axis-angle and rotation-vector operations in the caller's angle type.
   --  Radians are not assumed to be dimensionless: One_Radian states what one
   --  radian is, and values are divided by it on the way to native code and
   --  multiplied by it on the way back. A caller measuring angles in degrees
   --  supplies 180 / pi. The library cannot know which quantity means
   --  "angle": it rejects an Angle_Vectors or One_Radian that disagrees with
   --  Angle_Type, not an Angle_Type that is wrongly chosen.
   --  @formal Angle_Type Angle type with the floating-point model of
   --  Real_Type.
   --  @formal Angle_Vectors The caller's vector package of Angle_Type.
   --  @formal One_Radian One radian expressed in Angle_Type.
   generic
      --  Angle type or subtype, with the floating-point model of Real_Type.
      type Angle_Type is digits <>;
      --  The caller's vector package for rotation vectors.
      with package Angle_Vectors is new
        OpenCV.Core.Vectors (Element_Type => Angle_Type, Length => 3);
      --  One radian expressed in Angle_Type; positive and finite.
      One_Radian : Angle_Type;
   package Angles is

      --  A rotation angle. The record makes GNAT check its dimension.
      --  @field Value The angle.
      type Rotation_Angle is record
         Value : Angle_Type;
      end record;

      --  Unit quaternion rotating by Angle about Axis.
      --  @param Axis The rotation axis; it need not be unit length.
      --  @param Angle The rotation angle, written (Value => A).
      --  @return The unit quaternion.
      --  @exception OpenCV_Error As in OpenCV.Core.Quaternions, or when
      --  One_Radian is not positive and finite.
      function From_Axis_Angle
        (Axis : Vectors.Vector; Angle : Rotation_Angle) return Quaternion;

      --  Unit quaternion of a rotation vector (unit axis times angle).
      --  @param Rotation The rotation vector.
      --  @return The unit quaternion.
      --  @exception OpenCV_Error As for From_Axis_Angle.
      function From_Rotation_Vector
        (Rotation : Angle_Vectors.Vector) return Quaternion;

      --  Rotation vector of the normalized Value, with angle at most pi
      --  radians. Components are signed; Constraint_Error is raised if a
      --  range constraint of Angle_Type excludes one, also when the instance
      --  is compiled with checks suppressed (-gnatp or pragma Suppress).
      --  @param Value The quaternion.
      --  @return The rotation vector.
      --  @exception OpenCV_Error As for From_Axis_Angle, or when a scaled
      --  component is not finite.
      --  @exception Constraint_Error Raised when a finite scaled component is
      --  outside a range constraint of Angle_Type.
      function To_Rotation_Vector
        (Value : Quaternion) return Angle_Vectors.Vector;

   private

      pragma
        Compile_Time_Error
          (Angle_Type'Machine_Radix /= Real_Type'Machine_Radix
             or else Angle_Type'Machine_Mantissa /= Real_Type'Machine_Mantissa
             or else Angle_Type'Machine_Emax /= Real_Type'Machine_Emax,
           "Angle_Type must have the floating-point model of Real_Type");

   end Angles;

private

   --  Rejects a dimensioned Real_Type: One * One must still be a Real_Type.
   One                 : constant Real_Type := 1.0;
   Dimensionless_Guard : constant Real_Type := One * One;
   pragma Unreferenced (Dimensionless_Guard);

   pragma
     Compile_Time_Error
       (not ((Real_Type'Machine_Radix = 2
              and then Real_Type'Machine_Mantissa = 24
              and then Real_Type'Machine_Emax = 128
              and then Real_Type'Machine_Emin = -125
              and then Real_Type'Denorm)
             or else (Real_Type'Machine_Radix = 2
                      and then Real_Type'Machine_Mantissa = 53
                      and then Real_Type'Machine_Emax = 1024
                      and then Real_Type'Machine_Emin = -1021
                      and then Real_Type'Denorm)),
        "Real_Type is neither IEEE binary32 nor IEEE binary64");

   pragma
     Compile_Time_Error
       (Real_Type'First /= Real_Type'Base'First
          or else Real_Type'Last /= Real_Type'Base'Last,
        "Real_Type must not have a range constraint");

end OpenCV.Core.Generic_Quaternions;
