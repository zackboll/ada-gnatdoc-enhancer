--  SPDX-License-Identifier: Apache-2.0
with Lanes.Some;

--  Selected names that contain the word.
package Lanes.Users is

   --  Widen a number of lanes.
   --  @param Value The current width.
   --  @return The next width.
   function Widen (Value : Lanes.Some.Width) return Lanes.Some.Width;

end Lanes.Users;
