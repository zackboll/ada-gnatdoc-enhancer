with Ada.Streams;
with OpenCV.Core.Fixed_Matrices;
with OpenCV.Core.Generic_Affine_Transforms;
with OpenCV.Core.Generic_Matrix_Vector_Products;
with OpenCV.Core.Generic_Quaternions;
with OpenCV.Core.Vectors;

--  Native dual quaternion algebra and static rigid transformations.
--  In r + epsilon*d, r is dimensionless and all four coefficients of d
--  have the position dimension. Only d is divided by Translation_Unit
--  before calling OpenCV. The unit vector repeats the same positive finite
--  physical unit on all axes, as in Generic_Affine_Transforms.Homogeneous.
--
--  Rigid_Transform stores a unit rotation and a finite translation, not
--  dual coefficients. Coefficient round trips preserve the represented
--  pose to working precision, not necessarily the bits. Left * Right in
--  the algebra applies Right first when both are rigid; Compose applies
--  First, then Second. Rotations act on column vectors. Translation is the
--  destination-frame image of the origin and applies only to points.
--
--  Precision and range constraints are those of the supplied Quaternions
--  instance. Dimensioned quantities must use statically matching subtypes.
--  GNAT checks dimensions at code generation. Invalid inputs, non-finite
--  results and unavailable operations raise OpenCV_Error even when
--  ordinary Ada checks are suppressed.
--  @formal Real_Type Dimensionless native-precision floating type.
--  @formal Matrices Caller rotation matrix instance.
--  @formal Directions Caller dimensionless direction instance.
--  @formal Quaternions Caller rotation quaternion instance.
--  @formal Positions Caller position vector instance.
--  @formal Products Caller position matrix-vector product instance.
--  @formal Affines Caller affine instance over the same types.
--  @formal Dual_Coefficients Caller length-four position-coefficient instance.
--  @formal Translation_Unit One native translation unit on each axis.

generic
   type Real_Type is digits <>;
   with package Matrices is new OpenCV.Core.Fixed_Matrices (Real_Type, 3, 3);
   with package Directions is new OpenCV.Core.Vectors (Real_Type, 3);
   with package Quaternions is new
     OpenCV.Core.Generic_Quaternions (Real_Type, Matrices, Directions);
   with package Positions is new OpenCV.Core.Vectors (Real_Type, 3);
   with package Products is new
     OpenCV.Core.Generic_Matrix_Vector_Products
       (Real_Type,
        Matrices,
        Positions);
   with package Affines is new
     OpenCV.Core.Generic_Affine_Transforms
       (Real_Type,
        Matrices,
        Directions,
        Quaternions,
        Positions,
        Products);
   with package Dual_Coefficients is new OpenCV.Core.Vectors (Real_Type, 4);
   Translation_Unit : Positions.Vector;
package OpenCV.Core.Generic_Dual_Quaternions is

   --  General coefficients, with no unit or orthogonality invariant.
   --  @field Real Dimensionless WXYZ coefficients.
   --  @field Dual Length-valued WXYZ coefficients.
   type Dual_Quaternion is record
      Real : Quaternions.Quaternion;
      Dual : Dual_Coefficients.Vector;
   end record;

   --  A static proper rigid map. Defaults to identity. Stream input checks
   --  finite WXYZ and XYZ values and a unit rotation before replacing Item.
   type Rigid_Transform is private;

   --  Dimensionless scalar multiplier or divisor.
   type Factor is new Real_Type'Base;

   --  Whether the shim headers provide cv::DualQuat (4.5.2+).
   --  @return True when native dual quaternion operations are available.
   function Is_Available return Boolean;

   --  Zero-displacement identity rotation; no native operation required.
   --  @return The identity rigid transform.
   function Identity return Rigid_Transform;

   --  Component-wise sum.
   --  @param Left First summand.
   --  @param Right Second summand.
   --  @return The sum of the corresponding coefficients.
   function "+" (Left, Right : Dual_Quaternion) return Dual_Quaternion;

   --  Component-wise difference.
   --  @param Left Minuend.
   --  @param Right Subtrahend.
   --  @return The difference of the corresponding coefficients.
   function "-" (Left, Right : Dual_Quaternion) return Dual_Quaternion;

   --  Hamilton dual quaternion product.
   --  @param Left Left factor.
   --  @param Right Right factor.
   --  @return The product; multiplication is not commutative.
   function "*" (Left, Right : Dual_Quaternion) return Dual_Quaternion;

   --  Scale both parts by a dimensionless factor.
   --  @param Value General dual quaternion.
   --  @param Scale Finite dimensionless multiplier.
   --  @return The scaled coefficients.
   function "*"
     (Value : Dual_Quaternion; Scale : Factor) return Dual_Quaternion;

   --  Divide both parts by a nonzero dimensionless divisor.
   --  @param Value General dual quaternion.
   --  @param Divisor Finite nonzero dimensionless divisor.
   --  @return The divided coefficients.
   function "/"
     (Value : Dual_Quaternion; Divisor : Factor) return Dual_Quaternion;

   --  Quaternion conjugation of both parts, not dual-number conjugation.
   --  @param Value General dual quaternion.
   --  @return Both quaternion parts with XYZ negated.
   function Conjugate (Value : Dual_Quaternion) return Dual_Quaternion;

   --  Dual-number norm, in scalar W slots; zero when the real part is zero.
   --  @param Value General dual quaternion.
   --  @return The real magnitude and its dual correction.
   function Norm (Value : Dual_Quaternion) return Dual_Quaternion;

   --  Normalize both parts, projecting the dual part orthogonal to the real.
   --  @param Value General dual quaternion with a nonzero real part.
   --  @return The normalized coefficient pair.
   function Normalize (Value : Dual_Quaternion) return Dual_Quaternion;

   --  Algebraic inverse; a zero real part is not invertible.
   --  @param Value General dual quaternion with a nonzero real part.
   --  @return The multiplicative inverse.
   function Inverse (Value : Dual_Quaternion) return Dual_Quaternion;

   --  Normalize a finite nonzero rotation. Store the translation unchanged.
   --  @param Rotation Quaternion of the proper rotation.
   --  @param Translation Image of the source origin in the destination frame.
   --  @return The normalized rotation and exact translation.
   function From_Rotation_Translation
     (Rotation : Quaternions.Quaternion; Translation : Positions.Vector)
      return Rigid_Transform;

   --  Checked rigid conversion: reject nonunit or nonorthogonal coefficients.
   --  @param Value Candidate unit dual quaternion.
   --  @return The rigid map encoded by the two parts.
   function From_Coefficients (Value : Dual_Quaternion) return Rigid_Transform;

   --  Encode d = (0,t)*r/2 in the position dimension.
   --  @param Value Rigid map to encode.
   --  @return Dimensionless real and dimensioned dual coefficients.
   function Coefficients (Value : Rigid_Transform) return Dual_Quaternion;

   --  Stored unit rotation, with its quaternion sign preserved.
   --  @param Value Rigid map.
   --  @return The caller's rotation quaternion.
   function Rotation (Value : Rigid_Transform) return Quaternions.Quaternion;

   --  Stored physical translation.
   --  @param Value Rigid map.
   --  @return The caller's exact position vector type.
   function Translation (Value : Rigid_Transform) return Positions.Vector;

   --  Direction cosine matrix in the caller's exact matrix type.
   --  @param Value Rigid map.
   --  @return Its proper 3 x 3 rotation matrix.
   function Rotation_Matrix (Value : Rigid_Transform) return Matrices.Matrix;

   --  Construct from a proper DCM and a finite translation.
   --  @param Rotation Proper 3 x 3 rotation matrix.
   --  @param Translation Image of the source origin.
   --  @return The corresponding rigid map.
   function From_Rotation_Matrix
     (Rotation : Matrices.Matrix; Translation : Positions.Vector)
      return Rigid_Transform;

   --  Convert to the caller's exact affine type.
   --  @param Value Rigid map.
   --  @return The affine map with the same action on points.
   function To_Affine (Value : Rigid_Transform) return Affines.Transform;

   --  Convert a rigid affine value; reject scale, shear and reflections beyond
   --  the existing proper-rotation tolerance of the affine package.
   --  @param Value Candidate rigid affine map.
   --  @return The corresponding rigid map.
   function From_Affine (Value : Affines.Transform) return Rigid_Transform;

   --  Apply First, then Second.
   --  @param First Map applied to the input.
   --  @param Second Map applied to the result of First.
   --  @return The composite map.
   function Compose (First, Second : Rigid_Transform) return Rigid_Transform;

   --  Reverse the rigid transformation.
   --  @param Value Rigid map.
   --  @return The map from destination back to source.
   function Inverse (Value : Rigid_Transform) return Rigid_Transform;

   --  Rotate the position and add the translation.
   --  @param Value Rigid map.
   --  @param Point Position in the source frame.
   --  @return Position in the destination frame.
   function Transform_Point
     (Value : Rigid_Transform; Point : Positions.Vector)
      return Positions.Vector;

   --  Rotate a direction; never add the translation.
   --  @param Value Rigid map.
   --  @param Vector Direction in the source frame.
   --  @return Direction in the destination frame.
   function Transform_Vector
     (Value : Rigid_Transform; Vector : Directions.Vector)
      return Directions.Vector;

   --  Native screw-linear interpolation. T must be finite in 0 .. 1.
   --  Aligns Finish to Start's sign; a half-turn tie has no preferred arc.
   --  @param Start Pose at T = 0.
   --  @param Finish Pose at T = 1, up to equivalent sign.
   --  @param T Fraction of the screw motion.
   --  @return The interpolated rigid map.
   function Sclerp
     (Start, Finish : Rigid_Transform; T : Quaternions.Fraction)
      return Rigid_Transform;
   --  Native sign-aligned normalized linear blend of two rigid transforms.
   --  @param Start Pose at T = 0.
   --  @param Finish Pose at T = 1, up to equivalent sign.
   --  @param T Finite blend fraction in 0 .. 1.
   --  @return The normalized blended rigid map.
   function Blend
     (Start, Finish : Rigid_Transform; T : Quaternions.Fraction)
      return Rigid_Transform;

   --  Rotation of free vectors with their exact caller-supplied vector type.
   --  @formal Quantities Caller free-vector instance.
   generic
      --  Vector instance for a quantity such as velocity or acceleration.
      with package Quantities is new OpenCV.Core.Vectors (Real_Type, 3);
   package Free_Vectors is

      --  Rotate without translation; valid for static frame maps only.
      --  @param Value Rigid map; its translation is ignored.
      --  @param Vector Quantity in the source frame.
      --  @return The quantity in the destination frame, with the same type.
      function Transform_Vector
        (Value : Rigid_Transform; Vector : Quantities.Vector)
         return Quantities.Vector;
   end Free_Vectors;

   --  Homogeneous matrices use the same translation unit as the algebra.
   --  @formal Matrix4 Caller 4 x 4 matrix instance.
   generic
      --  Dimensionless 4 x 4 matrix instance.
      with package Matrix4 is new OpenCV.Core.Fixed_Matrices (Real_Type, 4, 4);
   package Homogeneous is

      --  Convert to the caller's exact homogeneous matrix type.
      --  @param Value Rigid map.
      --  @return The homogeneous matrix, with translation in Translation_Unit.
      function To_Matrix (Value : Rigid_Transform) return Matrix4.Matrix;

      --  Reject invalid bottom rows and matrices that are not rigid.
      --  @param Value Candidate homogeneous matrix in Translation_Unit.
      --  @return The corresponding rigid map.
      function From_Matrix (Value : Matrix4.Matrix) return Rigid_Transform;
   end Homogeneous;

private
   --  Initializes the stored offset without introducing a unit conversion.
   --  @return The zero position vector.
   function Zero_Translation return Positions.Vector;

   type Rigid_Transform is record
      Orientation : Quaternions.Quaternion := Quaternions.Identity;
      Offset      : Positions.Vector := Zero_Translation;
   end record;

   --  Read the seven scalars of a rigid transform and validate them.
   --  @param Stream Source of WXYZ and XYZ values in application units.
   --  @param Item Validated transform, unchanged on failure.
   --  @exception Ada.IO_Exceptions.Data_Error Invalid rotation or translation.
   --  @exception Ada.IO_Exceptions.End_Error Truncated input.
   procedure Read
     (Stream : not null access Ada.Streams.Root_Stream_Type'Class;
      Item   : out Rigid_Transform);

   --  Write the seven scalars in the same order as Read.
   --  @param Stream Destination stream.
   --  @param Item Rigid map to write.
   procedure Write
     (Stream : not null access Ada.Streams.Root_Stream_Type'Class;
      Item   : Rigid_Transform);
   for Rigid_Transform'Read use Read;
   for Rigid_Transform'Write use Write;

end OpenCV.Core.Generic_Dual_Quaternions;
