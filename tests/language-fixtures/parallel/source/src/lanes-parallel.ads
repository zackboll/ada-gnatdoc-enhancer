--  SPDX-License-Identifier: Apache-2.0
--  A library package named with the word.
package Lanes.Parallel is

   --  A number of lanes.
   type Width is range 0 .. 9;

   --  Count lanes.
   --  @param First The first lane.
   --  @return The number of lanes.
   function Count (First : Lane) return Width;

end Lanes.Parallel;
