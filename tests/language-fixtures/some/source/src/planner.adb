--  SPDX-License-Identifier: Apache-2.0
package body Planner is

   --  The bodies are not in the order of the specification.
   procedure some (Item : in out Policy) is
   begin
      Item.Some := True;
   end Some;

   function Some (Workers : Integer; Limit : Integer) return Policy is
      Item : Policy := Some (Workers);
   begin
      if Item.Workers > Limit then
         Item.Workers := Limit;
      end if;
      return Item;
   end Some;

   function Some (Workers : Integer) return Policy is
   begin
      return (Workers => Workers, Some => Workers > 1);
   end SOME;

   procedure Start (Some : Boolean; Workers : Integer := Max_Workers) is
      Item : Policy := Planner.Some (Workers, Limit => 4);
   begin
      if Some and then not Item.Some then
         Planner.Some (Item);
      end if;
   end Start;

   function Is_Some (Item : Policy) return Boolean is
   begin
      return Item.Some;
   end Is_Some;

   --  some do end Planner; function Some is
   procedure Finish is
      Text : constant String := "some do; end Planner; function Some is";
      Mark : constant Character := 'p';
      Total : Integer := 0;
   begin
      Some :
      for Index in Text'Range loop
         exit Some when Text (Index) /= Mark;
         Total := Total + 1;
      end loop Some;
      Block :
      declare
         Some : constant Integer := Total;
      begin
         Total := Some + 1;
      end Block;
   end Finish;

end Planner;
