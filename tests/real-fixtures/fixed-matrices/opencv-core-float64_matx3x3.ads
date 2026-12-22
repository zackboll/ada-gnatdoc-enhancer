with OpenCV.Core.Fixed_Matrices;

--  Fixed-size 3 x 3 matrix of Float64_Value elements, an instance of
--  OpenCV.Core.Fixed_Matrices corresponding to the native Matx33d alias.
--  Indices are zero-based and elements are addressed as (Row, Column) with
--  both in 0 .. 2. This is an ordinary Ada array value with no OpenCV native
--  handle. OpenCV.Core.Quaternions uses it for double-precision rotation
--  matrices.
package OpenCV.Core.Float64_Matx3x3 is new
  OpenCV.Core.Fixed_Matrices
    (Element_Type => Float64_Value,
     Row_Count    => 3,
     Column_Count => 3);
