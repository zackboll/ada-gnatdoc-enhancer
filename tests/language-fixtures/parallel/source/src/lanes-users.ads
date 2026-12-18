--  SPDX-License-Identifier: Apache-2.0
with Lanes.Parallel;

--  Selected names that contain the word.
package Lanes.Users is

   --  Widen a number of lanes.
   --  @param Value The current width.
   --  @return The next width.
   function Widen (Value : Lanes.Parallel.Width) return Lanes.Parallel.Width;

end Lanes.Users;
