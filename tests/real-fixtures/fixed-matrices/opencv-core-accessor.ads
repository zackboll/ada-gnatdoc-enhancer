with OpenCV.Core.UInt8_Vec2;
with OpenCV.Core.Float16_Vec3;
with OpenCV.Core.Float32_Vec4;
with OpenCV.Core.Float64_Vec2;
with OpenCV.Core.Float32_Matx3x3;
with OpenCV.Core.Float64_Matx3x3;
with OpenCV.Core.Float32_Matx4x4;
with OpenCV.Core.Float64_Matx4x4;

--  One operation for each consecutively imported qualified instance.

package OpenCV.Core.Accessor is

   --  Accepts the UInt8_Vec2 value.
   --  @param Value The value.
   procedure Use_UInt8_Vec2 (Value : OpenCV.Core.UInt8_Vec2.Vector);

   --  Accepts the Float16_Vec3 value.
   --  @param Value The value.
   procedure Use_Float16_Vec3 (Value : OpenCV.Core.Float16_Vec3.Vector);

   --  Accepts the Float32_Vec4 value.
   --  @param Value The value.
   procedure Use_Float32_Vec4 (Value : OpenCV.Core.Float32_Vec4.Vector);

   --  Accepts the Float64_Vec2 value.
   --  @param Value The value.
   procedure Use_Float64_Vec2 (Value : OpenCV.Core.Float64_Vec2.Vector);

   --  Accepts the Float32_Matx3x3 value.
   --  @param Value The value.
   procedure Use_Float32_Matx3x3 (Value : OpenCV.Core.Float32_Matx3x3.Matrix);

   --  Accepts the Float64_Matx3x3 value.
   --  @param Value The value.
   procedure Use_Float64_Matx3x3 (Value : OpenCV.Core.Float64_Matx3x3.Matrix);

   --  Accepts the Float32_Matx4x4 value.
   --  @param Value The value.
   procedure Use_Float32_Matx4x4 (Value : OpenCV.Core.Float32_Matx4x4.Matrix);

   --  Accepts the Float64_Matx4x4 value.
   --  @param Value The value.
   procedure Use_Float64_Matx4x4 (Value : OpenCV.Core.Float64_Matx4x4.Matrix);

end OpenCV.Core.Accessor;
