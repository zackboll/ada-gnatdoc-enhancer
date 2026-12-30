with OpenCV.Core.Fixed_Matrices;

--  Fixed-size 4 x 4 matrix of Float64_Value elements, an instance of
--  OpenCV.Core.Fixed_Matrices corresponding to the native Matx44d alias.
--  Indices are zero-based and elements are addressed as (Row, Column) with
--  both in 0 .. 3. This is an ordinary Ada array value with no OpenCV native
--  handle. OpenCV.Core.Affine_Transforms uses it for double-precision
--  homogeneous transformation matrices.
package OpenCV.Core.Float64_Matx4x4 is new
  OpenCV.Core.Fixed_Matrices
    (Element_Type => Float64_Value,
     Row_Count    => 4,
     Column_Count => 4);
